"""Resource-aware, capability-aware peer scheduler with explainability."""
import time


class Scheduler:
    """Select an available peer using fresh CPU/RAM, capacity, capabilities, and latency."""

    def __init__(self, metric_ttl=30.0):
        if metric_ttl <= 0:
            raise ValueError("metric_ttl must be positive")
        self.metric_ttl = float(metric_ttl)
        self.peer_loads = {}

    def update_peer_load(
        self,
        node_id,
        cpu_percent,
        memory_percent,
        active_tasks=0,
        timestamp=None,
        *,
        max_concurrent_tasks=None,
        capabilities=None,
        registered_tasks=None,
        latency_ms=None,
    ):
        if not isinstance(node_id, str) or not node_id.strip():
            raise ValueError("Node ID must be a non-empty string")
        for name, value in (("CPU", cpu_percent), ("Memory", memory_percent)):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 100:
                raise ValueError(f"{name} usage must be between 0 and 100")
        if isinstance(active_tasks, bool) or not isinstance(active_tasks, int) or active_tasks < 0:
            raise ValueError("active_tasks must be a non-negative integer")
        if max_concurrent_tasks is not None:
            if isinstance(max_concurrent_tasks, bool) or not isinstance(max_concurrent_tasks, int) or max_concurrent_tasks < 1:
                raise ValueError("max_concurrent_tasks must be a positive integer")

        previous = self.peer_loads.get(node_id, {})
        self.peer_loads[node_id] = {
            "cpu_percent": float(cpu_percent),
            "memory_percent": float(memory_percent),
            "active_tasks": active_tasks,
            "updated_at": float(timestamp if timestamp is not None else time.time()),
            "available": True,
            "max_concurrent_tasks": (
                max_concurrent_tasks
                if max_concurrent_tasks is not None
                else previous.get("max_concurrent_tasks")
            ),
            "capabilities": (
                set(capabilities)
                if capabilities is not None
                else previous.get("capabilities")
            ),
            "registered_tasks": (
                set(registered_tasks)
                if registered_tasks is not None
                else previous.get("registered_tasks")
            ),
            "latency_ms": (
                float(latency_ms)
                if latency_ms is not None
                else previous.get("latency_ms")
            ),
        }

    def set_peer_availability(self, node_id, available):
        if node_id not in self.peer_loads:
            raise ValueError(f"Unknown peer: {node_id}")
        if not isinstance(available, bool):
            raise ValueError("Availability must be a boolean")
        self.peer_loads[node_id]["available"] = available

    def increment_active_tasks(self, node_id):
        if node_id in self.peer_loads:
            self.peer_loads[node_id]["active_tasks"] += 1

    def decrement_active_tasks(self, node_id):
        if node_id in self.peer_loads:
            current = self.peer_loads[node_id]["active_tasks"]
            self.peer_loads[node_id]["active_tasks"] = max(0, current - 1)

    def _evaluate_peers(
        self,
        *,
        max_cpu_percent=100,
        max_memory_percent=100,
        required_capabilities=None,
        exclude_peers=None,
        strategy="least_cpu",
    ):
        now = time.time()
        required = set(required_capabilities or [])
        excluded_ids = set(exclude_peers or [])
        eligible = []
        excluded = []

        for node_id, load in self.peer_loads.items():
            if node_id in excluded_ids:
                excluded.append({"node_id": node_id, "reason": "excluded"})
                continue
            if not load["available"]:
                excluded.append({"node_id": node_id, "reason": "unavailable"})
                continue
            age = now - load["updated_at"]
            if age > self.metric_ttl:
                excluded.append({"node_id": node_id, "reason": f"stale_metrics ({age:.1f}s > {self.metric_ttl}s)"})
                continue
            if load["cpu_percent"] > max_cpu_percent:
                excluded.append({"node_id": node_id, "reason": f"cpu_exceeded ({load['cpu_percent']}% > {max_cpu_percent}%)"})
                continue
            if load["memory_percent"] > max_memory_percent:
                excluded.append({"node_id": node_id, "reason": f"memory_exceeded ({load['memory_percent']}% > {max_memory_percent}%)"})
                continue
            cap = load.get("max_concurrent_tasks")
            if cap is not None and load["active_tasks"] >= cap:
                excluded.append({"node_id": node_id, "reason": f"at_capacity ({load['active_tasks']}/{cap})"})
                continue
            if required:
                peer_caps = set(load.get("capabilities") or ()) | set(load.get("registered_tasks") or ())
                missing = required - peer_caps
                if missing:
                    excluded.append({"node_id": node_id, "reason": f"missing_capabilities ({sorted(missing)})"})
                    continue

            score = self._score_peer(node_id, load, strategy=strategy)
            eligible.append((node_id, load, score))

        return eligible, excluded

    @staticmethod
    def _score_peer(node_id, load, strategy="least_cpu"):
        if strategy == "weighted":
            cap = load.get("max_concurrent_tasks") or 8
            task_ratio = min(100.0, (load["active_tasks"] / max(1, cap)) * 100.0)
            latency_penalty = min(100.0, (load.get("latency_ms") or 0.0) / 5.0)
            composite = (
                0.45 * load["cpu_percent"]
                + 0.25 * load["memory_percent"]
                + 0.20 * task_ratio
                + 0.10 * latency_penalty
            )
            return (round(composite, 4), load["active_tasks"], node_id)
        return (
            load["cpu_percent"],
            load["memory_percent"],
            load["active_tasks"],
            node_id,
        )

    def select_peer(
        self,
        max_cpu_percent=100,
        max_memory_percent=100,
        *,
        required_capabilities=None,
        exclude_peers=None,
        strategy="least_cpu",
    ):
        eligible, _ = self._evaluate_peers(
            max_cpu_percent=max_cpu_percent,
            max_memory_percent=max_memory_percent,
            required_capabilities=required_capabilities,
            exclude_peers=exclude_peers,
            strategy=strategy,
        )
        if not eligible:
            raise RuntimeError("No available peers for task execution")
        selected, _, _ = min(eligible, key=lambda item: item[2])
        return selected

    def explain_selection(
        self,
        max_cpu_percent=100,
        max_memory_percent=100,
        *,
        required_capabilities=None,
        exclude_peers=None,
        strategy="least_cpu",
    ):
        eligible, excluded = self._evaluate_peers(
            max_cpu_percent=max_cpu_percent,
            max_memory_percent=max_memory_percent,
            required_capabilities=required_capabilities,
            exclude_peers=exclude_peers,
            strategy=strategy,
        )
        ranked = sorted(eligible, key=lambda item: item[2])
        return {
            "strategy": strategy,
            "selected": ranked[0][0] if ranked else None,
            "eligible": [
                {
                    "node_id": node_id,
                    "cpu_percent": load["cpu_percent"],
                    "memory_percent": load["memory_percent"],
                    "active_tasks": load["active_tasks"],
                    "max_concurrent_tasks": load.get("max_concurrent_tasks"),
                    "latency_ms": load.get("latency_ms"),
                    "score": score,
                }
                for node_id, load, score in ranked
            ],
            "excluded": excluded,
        }

    def remove_peer(self, node_id):
        return self.peer_loads.pop(node_id, None) is not None
