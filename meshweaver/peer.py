from dataclasses import dataclass, field
import time


@dataclass
class Peer:
    """Stores connection information about another MeshWeaver node."""

    node_id: str
    host: str
    port: int

    def __post_init__(self):
        if not isinstance(self.node_id, str) or not self.node_id.strip():
            raise ValueError("Node ID must be a non-empty string")

        if not isinstance(self.host, str) or not self.host.strip():
            raise ValueError("Host must be a non-empty string")

        if isinstance(self.port, bool) or not isinstance(self.port, int):
            raise ValueError("Port must be an integer")

        if not 1 <= self.port <= 65535:
            raise ValueError("Port must be between 1 and 65535")


@dataclass
class PeerHealth:
    """Tracks live health, latency, and capabilities for a registered peer."""

    node_id: str
    status: str = "online"  # online | degraded | offline
    last_seen: float = field(default_factory=time.time)
    consecutive_failures: int = 0
    latency_ms: float | None = None
    capabilities: list[str] = field(default_factory=list)
    registered_tasks: list[str] = field(default_factory=list)
    max_concurrent_tasks: int | None = None
    active_tasks: int = 0
    cpu_percent: float | None = None
    memory_percent: float | None = None


class PeerRegistry:
    """Maintains a collection of known MeshWeaver peers and their health state."""

    def __init__(self):
        self.peers = {}
        self.health: dict[str, PeerHealth] = {}

    def add_peer(self, peer):
        """Register a new peer."""
        if not isinstance(peer, Peer):
            raise TypeError("Expected a Peer object")

        if peer.node_id in self.peers:
            raise ValueError(f"Peer already exists: {peer.node_id}")

        self.peers[peer.node_id] = peer
        self.health[peer.node_id] = PeerHealth(node_id=peer.node_id)

    def upsert_peer(self, peer):
        """Insert a peer or update its host/port if already present."""
        if not isinstance(peer, Peer):
            raise TypeError("Expected a Peer object")
        existed = peer.node_id in self.peers
        self.peers[peer.node_id] = peer
        if not existed:
            self.health[peer.node_id] = PeerHealth(node_id=peer.node_id)
        else:
            self.health[peer.node_id].last_seen = time.time()
            self.health[peer.node_id].status = "online"
        return not existed

    def get_peer(self, node_id):
        """Retrieve a peer using its node ID."""
        return self.peers.get(node_id)

    def remove_peer(self, node_id):
        """Remove a peer using its node ID."""
        removed = self.peers.pop(node_id, None) is not None
        if removed:
            self.health.pop(node_id, None)
        return removed

    def get_all_peers(self):
        """Return all registered peers."""
        return list(self.peers.values())

    def get_health(self, node_id) -> PeerHealth | None:
        return self.health.get(node_id)

    def mark_seen(self, node_id, latency_ms=None):
        health = self.health.get(node_id)
        if health is None:
            return
        health.last_seen = time.time()
        health.consecutive_failures = 0
        health.status = "online"
        if latency_ms is not None:
            health.latency_ms = round(float(latency_ms), 3)

    def mark_failure(self, node_id, offline_threshold=3):
        health = self.health.get(node_id)
        if health is None:
            return 0
        health.consecutive_failures += 1
        health.status = "offline" if health.consecutive_failures >= offline_threshold else "degraded"
        return health.consecutive_failures

    def mark_offline(self, node_id):
        health = self.health.get(node_id)
        if health is not None:
            health.status = "offline"

    def update_metadata(
        self,
        node_id,
        *,
        cpu_percent=None,
        memory_percent=None,
        active_tasks=None,
        max_concurrent_tasks=None,
        capabilities=None,
        registered_tasks=None,
    ):
        health = self.health.get(node_id)
        if health is None:
            return
        health.last_seen = time.time()
        health.status = "online"
        health.consecutive_failures = 0
        if cpu_percent is not None:
            health.cpu_percent = float(cpu_percent)
        if memory_percent is not None:
            health.memory_percent = float(memory_percent)
        if active_tasks is not None:
            health.active_tasks = int(active_tasks)
        if max_concurrent_tasks is not None:
            health.max_concurrent_tasks = int(max_concurrent_tasks)
        if capabilities is not None:
            health.capabilities = list(capabilities)
        if registered_tasks is not None:
            health.registered_tasks = list(registered_tasks)

    def get_online_peers(self):
        return [
            peer for node_id, peer in self.peers.items()
            if self.health.get(node_id) and self.health[node_id].status != "offline"
        ]

    def __len__(self):
        return len(self.peers)
