
"""Least-load task scheduler for MeshWeaver."""

class Scheduler:
    """Selects the best available peer for task execution."""

    def __init__(self):
        self.peer_loads = {}

    def update_peer_load(self, node_id, cpu_percent, memory_percent):
        """Update the reported resource utilization of a peer."""

        if not isinstance(node_id, str) or not node_id.strip():
            raise ValueError("Node ID must be a non-empty string")

        for name, value in (
            ("CPU", cpu_percent),
            ("Memory", memory_percent)
        ):
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not 0 <= value <= 100
            ):
                raise ValueError(f"{name} usage must be between 0 and 100")

        self.peer_loads[node_id] = {
            "cpu_percent": float(cpu_percent),
            "memory_percent": float(memory_percent),
            "available": True
        }

    def set_peer_availability(self, node_id, available):
        """Update whether a peer can accept tasks."""

        if node_id not in self.peer_loads:
            raise ValueError(f"Unknown peer: {node_id}")

        if not isinstance(available, bool):
            raise ValueError("Availability must be a boolean")

        self.peer_loads[node_id]["available"] = available

    def select_peer(self):
        """Select the available peer with the lowest CPU usage."""

        available_peers = [
            (node_id, load)
            for node_id, load in self.peer_loads.items()
            if load["available"]
        ]

        if not available_peers:
            raise RuntimeError("No available peers for task execution")

        selected_node, _ = min(
            available_peers,
            key=lambda item: (
                item[1]["cpu_percent"],
                item[1]["memory_percent"],
                item[0]
            )
        )

        return selected_node

    def remove_peer(self, node_id):
        """Remove a peer from scheduler tracking."""
        return self.peer_loads.pop(node_id, None) is not None
