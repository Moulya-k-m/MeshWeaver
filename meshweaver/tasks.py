
"""Task lifecycle primitives used by MeshWeaver nodes."""

from __future__ import annotations

import asyncio
import time
import uuid

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class TaskRecord:
    task_id: str
    operation: str
    status: str = "pending"
    submitted_at: float = field(default_factory=time.time)
    started_at: float | None = None
    finished_at: float | None = None
    result: Any = None
    error: str | None = None
    executor: str | None = None

    def as_dict(self):
        return asdict(self)


class TaskManager:
    """In-memory task history with explicit lifecycle transitions."""

    TERMINAL = {"completed", "failed", "cancelled", "timed_out"}

    ALLOWED = {
        "pending": {"scheduled", "running", "failed", "cancelled"},
        "scheduled": {"running", "failed", "cancelled"},
        "running": {"completed", "failed", "cancelled", "timed_out"},
    }

    def __init__(self, history_limit: int = 1000):
        if history_limit < 1:
            raise ValueError("history_limit must be positive")

        self.history_limit = history_limit
        self.tasks: dict[str, TaskRecord] = {}
        self._lock = asyncio.Lock()

    async def create(
        self,
        operation: str,
        task_id: str | None = None
    ) -> TaskRecord:
        if not isinstance(operation, str) or not operation.strip():
            raise ValueError("operation must be a non-empty string")

        record = TaskRecord(
            task_id=task_id or uuid.uuid4().hex,
            operation=operation
        )

        async with self._lock:
            if record.task_id in self.tasks:
                raise ValueError(
                    f"Task already exists: {record.task_id}"
                )

            self.tasks[record.task_id] = record

            while len(self.tasks) > self.history_limit:
                oldest = next(iter(self.tasks))

                if self.tasks[oldest].status not in self.TERMINAL:
                    break

                self.tasks.pop(oldest)

        return record

    async def transition(
        self,
        task_id: str,
        status: str,
        **fields
    ) -> TaskRecord:

        async with self._lock:
            record = self.tasks.get(task_id)

            if record is None:
                raise KeyError(task_id)

            if status not in self.ALLOWED.get(record.status, set()):
                raise ValueError(
                    f"Invalid task transition: "
                    f"{record.status} -> {status}"
                )

            record.status = status

            if status == "running":
                record.started_at = time.time()

            if status in self.TERMINAL:
                record.finished_at = time.time()

            for key, value in fields.items():
                if (
                    not hasattr(record, key)
                    or key in {"task_id", "status"}
                ):
                    raise ValueError(f"Invalid task field: {key}")

                setattr(record, key, value)

            return record

    async def set_executor(
        self,
        task_id: str,
        executor: str
    ) -> TaskRecord:
        """Record which node executed a task."""

        if not isinstance(executor, str) or not executor.strip():
            raise ValueError("executor must be a non-empty string")

        async with self._lock:
            record = self.tasks.get(task_id)

            if record is None:
                raise KeyError(task_id)

            record.executor = executor

            return record

    def get(self, task_id: str):
        """Get one task by ID."""
        record = self.tasks.get(task_id)

        return record.as_dict() if record else None

    def list(self):
        """Return task history, newest first."""
        return [
            record.as_dict()
            for record in reversed(list(self.tasks.values()))
        ]
