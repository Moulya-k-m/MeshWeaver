from pathlib import Path

from day16_wk3.execution_tracker import ExecutionTracker
from day18_wk3.node_reliability import NodeReliability
from day20_wk4.remote_executor import RemoteExecutor
from day20_wk4.scheduler_integration import SchedulerIntegration
from day20_wk4.task_dispatcher import TaskDispatcher


class _RefreshingScheduler:
    """Refresh historical statistics before every scheduling decision."""

    def __init__(self, coordinator):
        self.coordinator = coordinator

    def select_node(self):
        self.coordinator.refresh_history()
        return self.coordinator.scheduler.select_node()

    def rank_nodes(self):
        self.coordinator.refresh_history()
        return self.coordinator.scheduler.rank_nodes()


class MeshWeaverCoordinator:
    """
    Connect the live Node, reliability-aware scheduler,
    remote executor, local fallback and execution tracker.
    """

    def __init__(
        self,
        node,
        local_executor=None,
        remote_executor=None,
        history_file="day16_wk3/execution_history.jsonl",
        minimum_history_tasks=5,
        max_report_age=15.0,
    ):
        if not hasattr(node, "table") or not hasattr(node, "scheduler"):
            raise ValueError("Node must provide table and scheduler")

        if not hasattr(node.scheduler, "load_reports"):
            raise ValueError("Node scheduler must provide load_reports")

        self.node = node
        self.history_file = Path(history_file)

        # Persistent task lifecycle tracking.
        self.tracker = ExecutionTracker(self.history_file)
        self.tracker.load_history()

        # Historical reliability and execution performance.
        self.reliability = NodeReliability(self.history_file)
        self.reliability.load_events()

        # Reuse the actual Node peer table and live load reports.
        self.scheduler = SchedulerIntegration(
            peer_table=node.table,
            reliability_stats=self.reliability.get_node_reliability(),
            execution_times=self.reliability.get_node_execution_times(),
            load_reports=node.scheduler.load_reports,
            minimum_history_tasks=minimum_history_tasks,
            max_report_age=max_report_age,
        )

        self._refreshing_scheduler = _RefreshingScheduler(self)

        if remote_executor is None:
            remote_executor = RemoteExecutor()

        self.dispatcher = TaskDispatcher(
            scheduler_integration=self._refreshing_scheduler,
            remote_executor=remote_executor,
            local_executor=local_executor,
            execution_tracker=self.tracker,
        )

    def refresh_history(self):
        """Reload history so new task outcomes affect future scheduling."""

        self.tracker.load_history()
        self.reliability.load_events()

        self.scheduler.scheduler.reliability_stats = (
            self.reliability.get_node_reliability()
        )

        self.scheduler.scheduler.execution_times = (
            self.reliability.get_node_execution_times()
        )

    def rank_nodes(self):
        """Return currently eligible nodes ranked by reliability."""

        return self._refreshing_scheduler.rank_nodes()

    def dispatch(self, task, *args, **kwargs):
        """Dispatch a task remotely or use the configured local fallback."""

        return self.dispatcher.dispatch(task, *args, **kwargs)
