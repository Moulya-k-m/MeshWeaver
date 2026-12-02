
"""
Day 20/23 - Load-aware scheduler integration.

Connects node reliability, resource monitoring,
workload information, and live peer data.
"""

import time

from day23_wk4.load_aware_scheduler import LoadAwareReliabilityScheduler


class SchedulerIntegration:

    def __init__(
        self,
        peer_table,
        reliability_stats,
        execution_times,
        load_reports,
        minimum_history_tasks=5,
        max_report_age=15.0,
    ):
        self.peer_table = peer_table
        self.load_reports = load_reports
        self.max_report_age = max_report_age

        self.scheduler = LoadAwareReliabilityScheduler(
            reliability_stats=reliability_stats,
            execution_times=execution_times,
            minimum_history_tasks=minimum_history_tasks,
        )

    def get_candidates(self):
        """Collect alive peers with valid, fresh resource reports."""

        candidates = []
        current_time = time.monotonic()

        for node_id, peer in self.peer_table.peers.items():

            if peer.state != "ALIVE":
                continue

            report = self.load_reports.get(node_id)

            if not isinstance(report, dict):
                continue

            received_at = report.get("received_at")

            if (
                not isinstance(received_at, (int, float))
                or isinstance(received_at, bool)
            ):
                continue

            age = current_time - received_at

            if age < 0 or age > self.max_report_age:
                continue

            snapshot = report.get("snapshot")

            if not isinstance(snapshot, dict):
                continue

            candidates.append({
                "node_id": node_id,
                "cpu": snapshot.get("cpu"),
                "ram": snapshot.get("ram"),
                "active_tasks": snapshot.get("active_tasks"),
                "alive": True,
                "report_fresh": True,
            })

        return candidates

    def rank_nodes(self):
        """Return eligible nodes ranked by reliability and workload."""

        return self.scheduler.rank_nodes(self.get_candidates())

    def select_node(self):
        """Select the best node with its connection information."""

        selected = self.scheduler.select_node(self.get_candidates())

        if selected is None:
            return None

        peer = self.peer_table.peers.get(selected["node_id"])

        if peer is None or peer.state != "ALIVE":
            return None

        return {
            **selected,
            "host": peer.host,
            "tcp_port": peer.tcp_port,
        }
