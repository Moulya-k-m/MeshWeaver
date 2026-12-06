
import time


class ClaimSafety:

    def __init__(self, task_store):
        self.task_store = task_store

    async def complete(self, task_id, worker_id, claim_id, result):
        async with self.task_store.condition:
            task = self.task_store.get(task_id)

            if (
                task is None
                or task.status != "RUNNING"
                or task.assigned_to != worker_id
                or task.claim_id != claim_id
            ):
                return False

            task.status = "COMPLETED"
            task.result = result
            task.error = None
            task.assigned_to = None
            task.started_at = None
            task.claim_id = None
            task.updated = time.time()

            self.task_store._save_task(task)
            self.task_store.condition.notify_all()

            return True

    async def fail(self, task_id, worker_id, claim_id, error):
        async with self.task_store.condition:
            task = self.task_store.get(task_id)

            if (
                task is None
                or task.status != "RUNNING"
                or task.assigned_to != worker_id
                or task.claim_id != claim_id
            ):
                return False

            task.status = "FAILED"
            task.error = str(error)
            task.assigned_to = None
            task.started_at = None
            task.claim_id = None
            task.updated = time.time()

            self.task_store._save_task(task)
            self.task_store.condition.notify_all()

            return True
