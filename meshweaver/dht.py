
import asyncio
import hashlib

from meshweaver.peer import Peer
from meshweaver.protocol import create_message, encode_message, decode_message


ID_BITS = 160


def generate_node_id(value: str) -> int:
    """Generate a 160-bit Kademlia node ID."""
    return int.from_bytes(
        hashlib.sha1(value.encode("utf-8")).digest(),
        byteorder="big"
    )


def xor_distance(id_a: int, id_b: int) -> int:
    """Calculate XOR distance between two node IDs."""
    if not (0 <= id_a < 2**ID_BITS):
        raise ValueError("Invalid first node ID")
    if not (0 <= id_b < 2**ID_BITS):
        raise ValueError("Invalid second node ID")
    return id_a ^ id_b


def bucket_index(local_id: int, remote_id: int) -> int:
    """Find the Kademlia routing bucket index."""
    distance = xor_distance(local_id, remote_id)
    return -1 if distance == 0 else distance.bit_length() - 1


def normalize_id(value):
    """Convert a string node ID or an integer ID into 160-bit form."""
    if isinstance(value, int) and not isinstance(value, bool):
        if not 0 <= value < 2**ID_BITS:
            raise ValueError("Invalid node ID")
        return value

    if isinstance(value, str):
        return generate_node_id(value)

    raise ValueError("Node ID must be a string or integer")


class RoutingTable:
    """Maintains known peers and finds closest nodes."""

    def __init__(self, local_node):
        self.local_node = local_node
        self.peers = {}

    def add_peer(self, peer):
        if peer.node_id != self.local_node.get_node_id():
            self.peers[peer.node_id] = peer

    def find_closest(self, target_id, count=20):
        target = normalize_id(target_id)

        peers = list(self.peers.values())
        peers.sort(
            key=lambda peer: xor_distance(
                normalize_id(peer.node_id), target
            )
        )
        return peers[:count]


class DHT:
    """Asynchronous Kademlia-style distributed hash table."""

    def __init__(self, node):
        self.node = node
        self.routing_table = RoutingTable(node)
        self.storage = {}

    async def _send_request(self, peer, message_type, payload):
        reader, writer = await asyncio.open_connection(
            peer.host, peer.port
        )

        try:
            message = create_message(
                message_type,
                self.node.get_node_id(),
                payload
            )
            writer.write(encode_message(message).encode())
            await writer.drain()

            data = await asyncio.wait_for(reader.readline(), timeout=5)
            if not data:
                raise ConnectionError("Empty response from peer")

            return decode_message(data.decode().strip())

        finally:
            writer.close()
            await writer.wait_closed()

    async def join(self, bootstrap_peer):
        """Join a network through a bootstrap peer."""
        self.routing_table.add_peer(bootstrap_peer)
        self.node.add_peer(bootstrap_peer)

        await self._send_request(
            bootstrap_peer,
            "find_node",
            {
                "target": self.node.get_node_id(),
                "joining_peer": {
                    "node_id": self.node.get_node_id(),
                    "host": self.node.host,
                    "port": self.node.port
                }
            }
        )

        return True

    async def handle_message(self, message):
        """Process incoming DHT messages."""
        message_type = message["type"]
        payload = message["payload"]

        if message_type == "ping":
            return create_message(
                "pong", self.node.get_node_id(),
                {"status": "alive"}
            )

        if message_type == "find_node":
            joining_peer = payload.get("joining_peer")

            if joining_peer:
                peer = Peer(**joining_peer)
                self.routing_table.add_peer(peer)
                try:
                    self.node.add_peer(peer)
                except ValueError:
                    pass

            peers = self.routing_table.find_closest(
                payload.get("target", self.node.get_node_id())
            )

            return create_message(
                "find_node_response",
                self.node.get_node_id(),
                {
                    "peers": [
                        {
                            "node_id": peer.node_id,
                            "host": peer.host,
                            "port": peer.port
                        }
                        for peer in peers
                    ]
                }
            )

        if message_type == "store":
            key = payload.get("key")
            self.storage[key] = payload.get("value")

            return create_message(
                "store_response",
                self.node.get_node_id(),
                {"status": "stored"}
            )

        if message_type == "find_value":
            return create_message(
                "find_value_response",
                self.node.get_node_id(),
                {"value": self.storage.get(payload.get("key"))}
            )

        return create_message(
            "error",
            self.node.get_node_id(),
            {"error": "Unsupported DHT message"}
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
                    {"key": key, "value": value}
                )
            except (OSError, asyncio.TimeoutError, ConnectionError):
                continue

        return True

    async def find_value(self, key):
        """Find data locally or through known peers."""
        if key in self.storage:
            return self.storage[key]

        target = generate_node_id(key)

        for peer in self.routing_table.find_closest(target):
            try:
                response = await self._send_request(
                    peer,
                    "find_value",
                    {"key": key}
                )

                value = response.get("payload", {}).get("value")

                if value is not None:
                    self.storage[key] = value
                    return value

            except (OSError, asyncio.TimeoutError, ConnectionError):
                continue

        return None
