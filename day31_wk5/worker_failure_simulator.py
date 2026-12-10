
from day28_wk5.node_recovery import NodeFailureRecovery
from day25_wk4.task_timeout import TaskTimeoutManager

class WorkerFailureSimulator:

    def __init__(self, task_store, timeout_seconds=30):
        self.task_store = task_store
        self.recovery = NodeFailureRecovery(task_store)
        self.timeout_manager = TaskTimeoutManager(
            task_store,
            timeout_seconds=timeout_seconds
        )

        self.failure_history = []

    async def simulate_worker_crash(self, worker_id):
        if not isinstance(worker_id, str) or not worker_id.strip():
            raise ValueError("worker_id must be a non-empty string")

        recovered = await self.recovery.recover_node(worker_id)

        failed = sum(
            1 for task in self.task_store.tasks.values()
            if task.status == "FAILED"
            and worker_id in (task.error or "")
        )

        self.failure_history.append({
            "worker_id": worker_id,
            "failure_type": "WORKER_CRASH",
            "recovered": recovered,
            "failed": failed
        })

        return {
            "worker_id": worker_id,
            "recovered": recovered,
            "failed": failed
        }

    async def simulate_execution_timeout(self, now=None):
        recovered = await self.task_store.requeue_timed_out(
            self.timeout_manager.timeout_seconds,
            now=now
        )

        failed = sum(
            1 for task in self.task_store.tasks.values()
            if task.status == "FAILED"
            and "Execution timeout" in (task.error or "")
        )

        self.failure_history.append({
            "failure_type": "EXECUTION_TIMEOUT",
            "recovered": recovered,
            "failed": failed
        })

        return {
            "recovered": recovered,
            "failed": failed
        }

    async def recover_failed_worker(self, worker_id):
        return await self.simulate_worker_crash(worker_id)

    def get_failure_report(self):
        counts = {
            "PENDING": 0,
            "RUNNING": 0,
            "COMPLETED": 0,
            "FAILED": 0
        }

        for task in self.task_store.tasks.values():
            if task.status in counts:
                counts[task.status] += 1

        return {
            "total_tasks": len(self.task_store.tasks),
            "task_counts": counts,
            "failure_events": len(self.failure_history),
            "recovery_history": list(self.failure_history)
        }