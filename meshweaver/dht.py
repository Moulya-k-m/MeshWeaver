
import asyncio
import hashlib

from meshweaver.peer import Peer
from meshweaver.protocol import (
    create_message,
    encode_message,
    decode_message,
)

ID_BITS = 256
BUCKET_COUNT = ID_BITS
DEFAULT_BUCKET_SIZE = 20
REQUEST_TIMEOUT = 5


# --------------------------------------------------
# Node ID utilities
# --------------------------------------------------

def generate_node_id(value: str) -> int:
    """Generate a 256-bit Kademlia node ID using SHA-256."""
    if not isinstance(value, str):
        raise TypeError("Node ID input must be a string")

    return int.from_bytes(
        hashlib.sha256(value.encode("utf-8")).digest(),
        byteorder="big",
    )


def hash_node_id(value: str) -> int:
    """Backward-compatible node ID hashing function."""
    return generate_node_id(value)


def normalize_id(value):
    """Convert string or integer IDs into 160-bit integers."""
    if isinstance(value, bool):
        raise ValueError("Invalid node ID")

    if isinstance(value, int):
        if not 0 <= value < 2**ID_BITS:
            raise ValueError("Invalid node ID")
        return value

    if isinstance(value, str):
        return generate_node_id(value)

    raise ValueError("Node ID must be a string or integer")


def xor_distance(id_a, id_b) -> int:
    """Calculate XOR distance between two node IDs."""
    return normalize_id(id_a) ^ normalize_id(id_b)


def bucket_index(local_id, remote_id) -> int:
    """Find the Kademlia bucket index."""
    distance = xor_distance(local_id, remote_id)

    if distance == 0:
        return -1

    return distance.bit_length() - 1


# --------------------------------------------------
# Routing table
# --------------------------------------------------

class RoutingTable:
    """Maintains known peers using Kademlia-style buckets."""

    def __init__(self, local_node, bucket_size=DEFAULT_BUCKET_SIZE):
        if isinstance(bucket_size, bool) or not isinstance(bucket_size, int):
            raise ValueError("Bucket size must be a positive integer")

        if bucket_size < 1:
            raise ValueError("Bucket size must be a positive integer")

        if hasattr(local_node, "get_node_id"):
            local_node = local_node.get_node_id()

        self.local_node = local_node
        self.local_id = normalize_id(local_node)
        self.bucket_size = bucket_size

        self.buckets = [[] for _ in range(BUCKET_COUNT)]
        self.peers = {}

    def bucket_index(self, node_id):
        """Return the bucket index for a node ID."""
        return bucket_index(self.local_id, node_id)

    def add_peer(self, peer):
        """Add a peer or refresh an existing peer."""
        if not isinstance(peer, Peer):
            raise TypeError("Expected a Peer object")

        if normalize_id(peer.node_id) == self.local_id:
            return False

        existing = self.peers.get(peer.node_id)

        if existing is not None:
            self.peers[peer.node_id] = peer

            index = self.bucket_index(peer.node_id)
            bucket = self.buckets[index]

            for position, current in enumerate(bucket):
                if current.node_id == peer.node_id:
                    bucket[position] = peer
                    break

            return True

        index = self.bucket_index(peer.node_id)
        bucket = self.buckets[index]

        if len(bucket) >= self.bucket_size:
            return False

        bucket.append(peer)
        self.peers[peer.node_id] = peer

        return True

    def get_peer(self, node_id):
        return self.peers.get(node_id)

    def get_all_peers(self):
        return list(self.peers.values())

    def remove_peer(self, node_id):
        """Remove a peer from its bucket."""
        peer = self.peers.pop(node_id, None)

        if peer is None:
            return False

        index = self.bucket_index(node_id)
        self.buckets[index] = [
            current
            for current in self.buckets[index]
            if current.node_id != node_id
        ]

        return True

    def find_closest(self, target_id, count=20):
        """Return peers ordered by XOR distance to the target."""
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ValueError("Count must be a non-negative integer")

        target = normalize_id(target_id)

        peers = list(self.peers.values())
        peers.sort(
            key=lambda peer: xor_distance(peer.node_id, target)
        )

        return peers[:count]

    def __len__(self):
        return len(self.peers)


# --------------------------------------------------
# Distributed hash table
# --------------------------------------------------

class DHT:
    """Asynchronous Kademlia-style distributed hash table."""

    def __init__(self, node):
        self.node = node
        self.node_id = node.get_node_id()
        self.routing_table = RoutingTable(self.node_id)
        self.storage = {}

    def add_peer(self, peer):
        """Add a peer to the routing table and node registry."""
        if peer.node_id == self.node_id:
            return False

        added = self.routing_table.add_peer(peer)

        if not added:
            return False

        try:
            self.node.add_peer(peer)
        except ValueError:
            # The peer may already exist in the node registry.
            pass

        return True

    def get_peers(self):
        """Return all known DHT peers."""
        return self.routing_table.get_all_peers()

    async def _send_request(self, peer, message_type, payload):
        """Send a request and wait for a response with a timeout."""
        writer = None

        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(peer.host, peer.port),
                timeout=REQUEST_TIMEOUT,
            )

            message = create_message(
                message_type,
                self.node_id,
                payload,
            )

            writer.write(encode_message(message).encode())
            await writer.drain()

            data = await asyncio.wait_for(
                reader.readline(),
                timeout=REQUEST_TIMEOUT,
            )

            if not data:
                raise ConnectionError("Empty response from peer")

            return decode_message(data.decode().strip())

        finally:
            if writer is not None:
                writer.close()

                try:
                    await writer.wait_closed()
                except OSError:
                    pass

    async def ping_peer(self, peer):
        """Check whether a peer responds to heartbeat requests."""
        try:
            response = await self._send_request(
                peer,
                "ping",
                {"check": "heartbeat"},
            )

            return (
                response.get("type") == "pong"
                and response.get("payload", {}).get("status") == "alive"
            )

        except (OSError, asyncio.TimeoutError, ConnectionError):
            return False

    async def join(self, bootstrap_peer):
        """Join a network through a bootstrap peer."""
        self.add_peer(bootstrap_peer)

        response = await self._send_request(
            bootstrap_peer, "find_node",
            {"target": self.node_id,
             "joining_peer": {"node_id": self.node_id,
                              "host": self.node.host,
                              "port": self.node.port}},
        )
        # Walk newly discovered peers in bounded rounds. This is a practical
        # iterative lookup; it avoids unbounded network crawling.
        discovered = response.get("payload", {}).get("peers", [])
        frontier = []
        for item in discovered:
            try:
                peer = Peer(**item)
                if self.add_peer(peer) and peer.node_id != bootstrap_peer.node_id:
                    frontier.append(peer)
            except (TypeError, ValueError):
                continue
        queried = {bootstrap_peer.node_id}
        for _ in range(3):
            if not frontier:
                break
            current, frontier = frontier, []
            for peer in current:
                if peer.node_id in queried:
                    continue
                queried.add(peer.node_id)
                try:
                    reply = await self._send_request(
                        peer, "find_node", {"target": self.node_id}
                    )
                    for item in reply.get("payload", {}).get("peers", []):
                        candidate = Peer(**item)
                        if candidate.node_id not in queried and self.add_peer(candidate):
                            frontier.append(candidate)
                except (OSError, asyncio.TimeoutError, ConnectionError, ValueError, TypeError):
                    continue
        return True

    async def handle_message(self, message):
        """Process incoming DHT messages."""
        message_type = message["type"]
        payload = message["payload"]

        if message_type == "ping":
            return create_message(
                "pong",
                self.node_id,
                {"status": "alive"},
            )

        if message_type == "find_node":
            joining_peer = payload.get("joining_peer")

            if joining_peer:
                peer = Peer(**joining_peer)
                self.add_peer(peer)

            peers = self.routing_table.find_closest(
                payload.get("target", self.node_id)
            )

            return create_message(
                "find_node_response",
                self.node_id,
                {
                    "peers": [
                        {
                            "node_id": peer.node_id,
                            "host": peer.host,
                            "port": peer.port,
                        }
                        for peer in peers
                    ]
                },
            )

        if message_type == "store":
            key = payload.get("key")
            self.storage[key] = payload.get("value")

            return create_message(
                "store_response",
                self.node_id,
                {"status": "stored"},
            )

        if message_type == "find_value":
            return create_message(
                "find_value_response",
                self.node_id,
                {"value": self.storage.get(payload.get("key")),
                 "peers": [{"node_id": peer.node_id, "host": peer.host, "port": peer.port}
                           for peer in self.routing_table.find_closest(
                               generate_node_id(payload.get("key", "")))]},
            )

        return create_message(
            "error",
            self.node_id,
            {"error": "Unsupported DHT message"},
        )

    async def store(self, key, value):
        """Store data locally and replicate to known peers."""
        self.storage[key] = value
        target = generate_node_id(key)

        for peer in self.routing_table.find_closest(target):
            try:
                await self._send_request(
                    peer,
                    "store",
                    {"key": key, "value": value},
                )
            except (OSError, asyncio.TimeoutError, ConnectionError):
                continue

        return True

    async def find_value(self, key):
        """Find data locally or through known peers."""
        if key in self.storage:
            return self.storage[key]

        target = generate_node_id(key)

        candidates = self.routing_table.find_closest(target)
        queried = set()
        for _ in range(3):
            if not candidates:
                break
            current, candidates = candidates, []
            for peer in current:
                if peer.node_id in queried:
                    continue
                queried.add(peer.node_id)
                try:
                    response = await self._send_request(peer, "find_value", {"key": key})
                    value = response.get("payload", {}).get("value")
                    if value is not None:
                        self.storage[key] = value
                        return value
                    for item in response.get("payload", {}).get("peers", []):
                        candidate = Peer(**item)
                        if candidate.node_id not in queried:
                            self.add_peer(candidate)
                            candidates.append(candidate)
                except (OSError, asyncio.TimeoutError, ConnectionError, ValueError, TypeError):
                    continue
        return None
