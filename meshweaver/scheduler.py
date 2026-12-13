"""Resource-aware peer scheduler with stale-metric protection."""
import time


class Scheduler:
    """Select the least-loaded available peer from recent CPU/RAM snapshots."""

    def __init__(self, metric_ttl=30.0):
        if metric_ttl <= 0:
            raise ValueError("metric_ttl must be positive")
        self.metric_ttl = float(metric_ttl)
        self.peer_loads = {}

    def update_peer_load(self, node_id, cpu_percent, memory_percent,
                         active_tasks=0, timestamp=None):
        if not isinstance(node_id, str) or not node_id.strip():
            raise ValueError("Node ID must be a non-empty string")
        for name, value in (("CPU", cpu_percent), ("Memory", memory_percent)):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 100:
                raise ValueError(f"{name} usage must be between 0 and 100")
        if isinstance(active_tasks, bool) or not isinstance(active_tasks, int) or active_tasks < 0:
            raise ValueError("active_tasks must be a non-negative integer")
        self.peer_loads[node_id] = {
            "cpu_percent": float(cpu_percent),
            "memory_percent": float(memory_percent),
            "active_tasks": active_tasks,
            "updated_at": float(timestamp if timestamp is not None else time.time()),
            "available": True,
        }

    def set_peer_availability(self, node_id, available):
        if node_id not in self.peer_loads:
            raise ValueError(f"Unknown peer: {node_id}")
        if not isinstance(available, bool):
            raise ValueError("Availability must be a boolean")
        self.peer_loads[node_id]["available"] = available

    def select_peer(self, max_cpu_percent=100, max_memory_percent=100):
        now = time.time()
        candidates = []
        for node_id, load in self.peer_loads.items():
            fresh = now - load["updated_at"] <= self.metric_ttl
            within_limits = (load["cpu_percent"] <= max_cpu_percent and
                             load["memory_percent"] <= max_memory_percent)
            if load["available"] and fresh and within_limits:
                candidates.append((node_id, load))
        if not candidates:
            raise RuntimeError("No available peers for task execution")
        selected, _ = min(candidates, key=lambda item: (
            item[1]["cpu_percent"], item[1]["memory_percent"],
            item[1]["active_tasks"], item[0]))
        return selected

    def remove_peer(self, node_id):
        return self.peer_loads.pop(node_id, None) is not None
