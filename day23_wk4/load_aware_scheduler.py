
"""
Day 23 - Load-Aware Reliability Scheduler.

Extends the existing reliability-aware scheduler with
current workload information to improve multi-node distribution.
"""

from day19_wk3.reliability_scheduler import ReliabilityAwareScheduler


class LoadAwareReliabilityScheduler(ReliabilityAwareScheduler):
    """
    Rank nodes using historical reliability, resource availability,
    execution performance, and current active task count.
    """

    def __init__(
        self,
        reliability_stats,
        execution_times,
        minimum_history_tasks=5,
        load_penalty_per_task=2.0,
        max_load_penalty=30.0,
    ):
        super().__init__(
            reliability_stats=reliability_stats,
            execution_times=execution_times,
            minimum_history_tasks=minimum_history_tasks,
        )

        if (
            not isinstance(load_penalty_per_task, (int, float))
            or isinstance(load_penalty_per_task, bool)
            or load_penalty_per_task < 0
        ):
            raise ValueError(
                "load_penalty_per_task must be a non-negative number"
            )

        if (
            not isinstance(max_load_penalty, (int, float))
            or isinstance(max_load_penalty, bool)
            or max_load_penalty < 0
        ):
            raise ValueError(
                "max_load_penalty must be a non-negative number"
            )

        self.load_penalty_per_task = float(load_penalty_per_task)
        self.max_load_penalty = float(max_load_penalty)

    def _score_node(self, node):
        """Adjust the reliability score using the current node workload."""

        result = super()._score_node(node)

        if result is None:
            return None

        active_tasks = result["active_tasks"]

        base_score = result["score"]

        load_penalty = min(
            active_tasks * self.load_penalty_per_task,
            self.max_load_penalty,
        )

        adjusted_score = max(0.0, base_score - load_penalty)

        result["base_score"] = base_score
        result["load_penalty"] = round(load_penalty, 2)
        result["score"] = round(adjusted_score, 2)

        result["reason"] += (
            f" Current workload: {active_tasks} active tasks; "
            f"load penalty: {load_penalty:.2f} points."
        )

        return result
