
"""
Day 20 - Task Dispatcher

Connects reliability-aware node selection with
remote execution and safe local fallback.
"""


class TaskDispatcher:

    def __init__(
        self,
        scheduler_integration,
        remote_executor,
        local_executor=None,
    ):
        self.scheduler_integration = scheduler_integration
        self.remote_executor = remote_executor
        self.local_executor = local_executor

    def dispatch(self, task, *args, **kwargs):
        """
        Select a suitable node and execute the task.

        Remote execution is attempted when a suitable node exists.
        Local fallback is used only when no remote node is available.
        """

        selected = self.scheduler_integration.select_node()

        if selected is None:
            return self._execute_locally(task, *args, **kwargs)

        try:
            return self.remote_executor(
                host=selected["host"],
                tcp_port=selected["tcp_port"],
                task=task,
                args=args,
                kwargs=kwargs,
            )

        except Exception:
            # Do not automatically retry locally after an uncertain
            # remote execution failure: the task may already have run.
            raise

    def _execute_locally(self, task, *args, **kwargs):
        """Execute locally only when no remote node is available."""

        if self.local_executor is None:
            raise RuntimeError(
                "No suitable remote node and no local executor available"
            )

        return self.local_executor(task, *args, **kwargs)
