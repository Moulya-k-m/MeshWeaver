
import asyncio
import time
import uuid

from collections import deque
from dataclasses import dataclass, asdict

try:
    from .journal import Journal
except ImportError:
    from journal import Journal


@dataclass
class Task:
    task_id: str
    payload: dict
    status: str = "PENDING"
    assigned_to: str = None
    result: object = None
    error: str = None
    retries: int = 0
    max_retries: int = 3
    hops: int = 0
    origin: str = None
    created: float = 0.0
    updated: float = 0.0
    started_at: float = None
    claim_id: str = None


class TaskStore:

    def __init__(
        self,
        node_id=None,
        max_retries=3,
        journal=None,
        journal_path=None
    ):
        # Preserve compatibility with TaskStore(journal_object)
        if node_id is not None and not isinstance(node_id, str):
            if journal is None:
                journal = node_id
                node_id = None

        self.node_id = node_id
        self.max_retries = max_retries
        self.tasks = {}
        self.pending = deque()
        self.condition = asyncio.Condition()

        if journal is None and journal_path is not None:
            journal = Journal(journal_path)

        self.journal = journal
        self.recovered_count = 0

        if self.journal:
            self._restore_from_journal()

    @property
    def recovered(self):
        return self.recovered_count

    def _save_task(self, task):
        if self.journal:
            self.journal.write({
                "op": "task",
                "task": asdict(task)
            })

    def _restore_from_journal(self):
        saved_tasks = self.journal.load()

        for task_data in saved_tasks.values():
            task_data.setdefault("started_at", None)

            task = Task(**task_data)
            self.tasks[task.task_id] = task

        for task in self.tasks.values():

            if task.status == "RUNNING":
                task.status = "PENDING"
                task.assigned_to = None
                task.started_at = None
                task.updated = time.time()

                self.recovered_count += 1
                self._save_task(task)

            if task.status == "PENDING":
                self.pending.append(task.task_id)

    async def add(
        self,
        payload,
        max_retries=None,
        origin=None,
        task_id=None,
        hops=0
    ):
        task_id = task_id or str(uuid.uuid4())

        if task_id in self.tasks:
            raise ValueError(f"Task already exists: {task_id}")

        now = time.time()

        task = Task(
            task_id=task_id,
            payload=payload,
            status="PENDING",
            retries=0,
            max_retries=(
                self.max_retries
                if max_retries is None
                else max_retries
            ),
            hops=hops,
            origin=origin,
            created=now,
            updated=now
        )

        async with self.condition:
            self.tasks[task_id] = task
            self.pending.append(task_id)

            self._save_task(task)
            self.condition.notify_all()

        return task_id

    async def add_task(self, payload, max_retries=None, origin=None):
        return await self.add(payload, max_retries, origin)

    async def claim(self, worker_id, timeout=None):
        async with self.condition:

            if timeout is None:
                while not self.pending:
                    await self.condition.wait()

            else:
                deadline = time.monotonic() + timeout

                while not self.pending:
                    remaining = deadline - time.monotonic()

                    if remaining <= 0:
                        return None

                    try:
                        await asyncio.wait_for(
                            self.condition.wait(),
                            timeout=remaining
                        )
                    except asyncio.TimeoutError:
                        return None

            task_id = self.pending.popleft()
            task = self.tasks[task_id]

            now = time.time()

            task.status = "RUNNING"
            task.claim_id = str(uuid.uuid4())
            task.assigned_to = worker_id
            task.updated = now
            task.started_at = now

            self._save_task(task)

            return task

    def get(self, task_id):
        return self.tasks.get(task_id)

    async def get_task(self, task_id):
        return self.get(task_id)

    async def get_all_tasks(self):
        return list(self.tasks.values())

    def active_count(self):
        return sum(
            1 for task in self.tasks.values()
            if task.status in ("PENDING", "RUNNING")
        )

    def stats(self):
        counts = {
            "PENDING": 0,
            "RUNNING": 0,
            "COMPLETED": 0,
            "FAILED": 0
        }

        for task in self.tasks.values():
            counts[task.status] += 1

        return counts

    async def complete(self, task_id, result):
        async with self.condition:
            task = self.tasks.get(task_id)

            if not task or task.status != "RUNNING":
                return False

            task.status = "COMPLETED"
            task.result = result
            task.error = None
            task.assigned_to = None
            task.started_at = None
            task.updated = time.time()

            self._save_task(task)
            self.condition.notify_all()

            return True

    async def fail(self, task_id, error):
        async with self.condition:
            task = self.tasks.get(task_id)

            if not task or task.status != "RUNNING":
                return False

            task.status = "FAILED"
            task.error = str(error)
            task.assigned_to = None
            task.started_at = None
            task.updated = time.time()

            self._save_task(task)
            self.condition.notify_all()

            return True

    async def retry(self, task_id):
        async with self.condition:
            task = self.tasks.get(task_id)

            if not task or task.status != "FAILED":
                return False

            if task.retries >= task.max_retries:
                return False

            task.retries += 1
            task.status = "PENDING"
            task.error = None
            task.assigned_to = None
            task.started_at = None
            task.updated = time.time()

            self.pending.append(task_id)

            self._save_task(task)
            self.condition.notify_all()

            return True

    async def requeue_from(self, node_id):
        recovered = 0

        async with self.condition:
            for task in self.tasks.values():

                if (
                    task.status != "RUNNING"
                    or task.assigned_to != node_id
                ):
                    continue

                task.assigned_to = None
                task.started_at = None
                task.updated = time.time()
                task.claim_id = None

                if task.retries >= task.max_retries:
                    task.status = "FAILED"
                    task.error = (
                        f"Recovery limit exhausted after "
                        f"{task.retries} retries; failed node: {node_id}"
                    )

                else:
                    task.retries += 1
                    task.status = "PENDING"
                    task.error = None

                    self.pending.append(task.task_id)
                    recovered += 1

                self._save_task(task)

            if recovered:
                self.condition.notify_all()

        return recovered

    async def requeue_timed_out(self, timeout_seconds, now=None):

        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, (int, float))
            or timeout_seconds <= 0
        ):
            raise ValueError(
                "timeout_seconds must be a positive number"
            )

        current_time = time.time() if now is None else now
        recovered = 0

        async with self.condition:
            for task in self.tasks.values():

                if (
                    task.status != "RUNNING"
                    or task.started_at is None
                ):
                    continue

                if current_time - task.started_at < timeout_seconds:
                    continue

                task.assigned_to = None
                task.started_at = None
                task.updated = current_time
                task.claim_id = None

                if task.retries >= task.max_retries:
                    task.status = "FAILED"
                    task.error = (
                        f"Execution timeout after {timeout_seconds} seconds; "
                        "retry limit exhausted"
                    )

                else:
                    task.retries += 1
                    task.status = "PENDING"
                    task.error = None

                    self.pending.append(task.task_id)
                    recovered += 1

                self._save_task(task)

            if recovered:
                self.condition.notify_all()

        return recovered

    def close(self):
        if self.journal:
            self.journal.close()
            self.journal = None
