
"""
Day 20/21 - Task Dispatcher

Connects reliability-aware node selection,
remote execution, local fallback, and execution tracking.
"""

import time


class TaskDispatcher:

    def __init__(
        self,
        scheduler_integration,
        remote_executor,
        local_executor=None,
        execution_tracker=None,
    ):
        self.scheduler_integration = scheduler_integration
        self.remote_executor = remote_executor
        self.local_executor = local_executor
        self.execution_tracker = execution_tracker

    def dispatch(self, task, *args, **kwargs):
        """
        Select a node, execute the task, and track its lifecycle.
        """

        started_at = time.perf_counter()

        task_id = None

        if self.execution_tracker is not None:
            task_id = self.execution_tracker.submit()

        try:
            selected = self.scheduler_integration.select_node()

        except Exception as error:
            if task_id is not None:
                self.execution_tracker.fail(
                    task_id,
                    None,
                    error,
                    duration_seconds=self._duration(started_at),
                    execution_mode="SCHEDULER",
                )
            raise

        if selected is None:
            return self._execute_locally(
                task,
                task_id,
                started_at,
                *args,
                **kwargs,
            )

        node_id = selected.get("node_id", selected.get("host"))

        if task_id is not None:
            self.execution_tracker.assign(
                task_id,
                node_id,
                execution_mode="REMOTE",
            )

        try:
            result = self.remote_executor(
                host=selected["host"],
                tcp_port=selected["tcp_port"],
                task=task,
                args=args,
                kwargs=kwargs,
            )

        except Exception as error:
            if task_id is not None:
                self.execution_tracker.fail(
                    task_id,
                    node_id,
                    error,
                    duration_seconds=self._duration(started_at),
                    execution_mode="REMOTE",
                )
            raise

        if task_id is not None:
            self.execution_tracker.complete(
                task_id,
                node_id,
                result,
                duration_seconds=self._duration(started_at),
                execution_mode="REMOTE",
            )

        return result

    def _execute_locally(
        self,
        task,
        task_id,
        started_at,
        *args,
        **kwargs,
    ):
        """Execute locally only when no suitable remote node exists."""

        if task_id is not None:
            self.execution_tracker.assign(
                task_id,
                "LOCAL",
                execution_mode="LOCAL",
            )

        try:
            if self.local_executor is None:
                raise RuntimeError(
                    "No suitable remote node and no local executor available"
                )

            result = self.local_executor(task, *args, **kwargs)

        except Exception as error:
            if task_id is not None:
                self.execution_tracker.fail(
                    task_id,
                    "LOCAL",
                    error,
                    duration_seconds=self._duration(started_at),
                    execution_mode="LOCAL",
                )
            raise

        if task_id is not None:
            self.execution_tracker.complete(
                task_id,
                "LOCAL",
                result,
                duration_seconds=self._duration(started_at),
                execution_mode="LOCAL",
            )

        return result

    @staticmethod
    def _duration(started_at):
        return round(time.perf_counter() - started_at, 6)
