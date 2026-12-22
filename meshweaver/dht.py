"""Kademlia-inspired asynchronous distributed hash table for MeshWeaver."""
import asyncio
import hashlib
import os
import time

from meshweaver.peer import Peer
from meshweaver.protocol import (
    create_message,
    decode_message,
    encode_message,
    read_bounded_line,
)
from meshweaver.serialization import MAX_MESSAGE_BYTES

ID_BITS = 256
BUCKET_COUNT = ID_BITS
DEFAULT_BUCKET_SIZE = 20
REQUEST_TIMEOUT = 5
ALPHA = 3
DEFAULT_REPLICATION_FACTOR = 3
DEFAULT_STORAGE_TTL = 3600.0
BUCKET_REFRESH_INTERVAL = 60.0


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


def sha1_node_id(value: str) -> int:
    """Generate a 160-bit SHA-1 node ID (classic Kademlia identifier helper)."""
    if not isinstance(value, str):
        raise TypeError("Node ID input must be a string")

    return int.from_bytes(
        hashlib.sha1(value.encode("utf-8")).digest(),
        byteorder="big",
    )


def hash_node_id(value: str) -> int:
    """Backward-compatible node ID hashing function."""
    return generate_node_id(value)


def normalize_id(value):
    """Convert string or integer IDs into 256-bit integers."""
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
    """Maintains known peers using Kademlia-style MRU-ordered buckets."""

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
        self.peer_last_seen: dict[str, float] = {}
        now = time.time()
        self.bucket_last_updated: list[float] = [now for _ in range(BUCKET_COUNT)]

    def bucket_index(self, node_id):
        """Return the bucket index for a node ID."""
        return bucket_index(self.local_id, node_id)

    def add_peer(self, peer):
        """Add a peer or refresh an existing peer (moving it to MRU tail)."""
        if not isinstance(peer, Peer):
            raise TypeError("Expected a Peer object")

        if normalize_id(peer.node_id) == self.local_id:
            return False

        now = time.time()
        index = self.bucket_index(peer.node_id)
        bucket = self.buckets[index]
        existing = self.peers.get(peer.node_id)

        if existing is not None:
            self.peers[peer.node_id] = peer
            self.peer_last_seen[peer.node_id] = now
            self.bucket_last_updated[index] = now

            for position, current in enumerate(bucket):
                if current.node_id == peer.node_id:
                    bucket.pop(position)
                    bucket.append(peer)
                    break

            return True

        if len(bucket) >= self.bucket_size:
            return False

        bucket.append(peer)
        self.peers[peer.node_id] = peer
        self.peer_last_seen[peer.node_id] = now
        self.bucket_last_updated[index] = now

        return True

    def get_lru_peer(self, index):
        """Return the least-recently-seen peer in a bucket, or None."""
        if not 0 <= index < BUCKET_COUNT:
            return None
        bucket = self.buckets[index]
        return bucket[0] if bucket else None

    def replace_peer(self, stale_node_id, new_peer):
        """Evict a stale peer and insert a replacement peer if same bucket."""
        if not isinstance(new_peer, Peer):
            raise TypeError("Expected a Peer object")
        if normalize_id(new_peer.node_id) == self.local_id:
            return False
        self.remove_peer(stale_node_id)
        return self.add_peer(new_peer)

    def get_peer(self, node_id):
        return self.peers.get(node_id)

    def get_all_peers(self):
        return list(self.peers.values())

    def remove_peer(self, node_id):
        """Remove a peer from its bucket."""
        peer = self.peers.pop(node_id, None)
        self.peer_last_seen.pop(node_id, None)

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

    def get_stale_buckets(self, refresh_interval=BUCKET_REFRESH_INTERVAL):
        """Return indices of populated buckets that have not been refreshed recently."""
        now = time.time()
        return [
            idx
            for idx, bucket in enumerate(self.buckets)
            if bucket and (now - self.bucket_last_updated[idx]) >= refresh_interval
        ]

    def stats(self):
        """Return routing table summary statistics."""
        non_empty = [idx for idx, b in enumerate(self.buckets) if b]
        return {
            "total_peers": len(self.peers),
            "non_empty_buckets": len(non_empty),
            "bucket_count": BUCKET_COUNT,
            "bucket_size": self.bucket_size,
        }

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
        self._storage_meta: dict[str, dict] = {}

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

    async def add_or_refresh_peer(self, peer):
        """Add a peer, evicting an unresponsive LRU peer if its bucket is full."""
        if peer.node_id == self.node_id:
            return False
        if self.add_peer(peer):
            return True
        index = self.routing_table.bucket_index(peer.node_id)
        lru = self.routing_table.get_lru_peer(index)
        if lru is None:
            return False
        alive = await self.ping_peer(lru)
        if alive:
            # Move responsive LRU peer to MRU tail.
            self.routing_table.add_peer(lru)
            return False
        replaced = self.routing_table.replace_peer(lru.node_id, peer)
        if replaced:
            if hasattr(self.node, "peer_registry") and hasattr(self.node.peer_registry, "remove_peer"):
                self.node.peer_registry.remove_peer(lru.node_id)
            try:
                self.node.add_peer(peer)
            except ValueError:
                pass
        return replaced

    def get_peers(self):
        """Return all known DHT peers."""
        return self.routing_table.get_all_peers()

    async def _send_request(self, peer, message_type, payload):
        """Send a request and wait for a response with a timeout."""
        writer = None
        auth_token = getattr(self.node, "auth_token", None)

        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(
                    peer.host,
                    peer.port,
                    limit=MAX_MESSAGE_BYTES + 1024,
                ),
                timeout=REQUEST_TIMEOUT,
            )

            message = create_message(
                message_type,
                self.node_id,
                payload,
                auth_token=auth_token,
            )

            writer.write(encode_message(message).encode("utf-8"))
            await writer.drain()

            data = await read_bounded_line(
                reader,
                max_bytes=MAX_MESSAGE_BYTES,
                timeout=REQUEST_TIMEOUT,
            )

            if not data:
                raise ConnectionError("Empty response from peer")

            return decode_message(data.decode("utf-8").strip(), auth_token=auth_token)

        finally:
            if writer is not None:
                writer.close()

                try:
                    await writer.wait_closed()
                except (OSError, asyncio.CancelledError):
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

        except (OSError, asyncio.TimeoutError, ConnectionError, ValueError):
            return False

    async def find_node(self, target_id, joining_peer=None, max_rounds=4, count=20):
        """Bounded iterative Kademlia node lookup for target_id."""
        candidates = self.routing_table.find_closest(target_id, count=count)
        queried = set()
        discovered = {peer.node_id: peer for peer in candidates}

        for _ in range(max_rounds):
            pending = [p for p in candidates if p.node_id not in queried][:ALPHA]
            if not pending:
                break

            async def _query(peer):
                queried.add(peer.node_id)
                payload = {"target": target_id}
                if joining_peer is not None:
                    payload["joining_peer"] = joining_peer
                try:
                    return await self._send_request(peer, "find_node", payload)
                except (OSError, asyncio.TimeoutError, ConnectionError, ValueError):
                    return None

            replies = await asyncio.gather(*(_query(p) for p in pending))
            progressed = False
            for reply in replies:
                if not reply or reply.get("type") != "find_node_response":
                    continue
                for item in reply.get("payload", {}).get("peers", []):
                    try:
                        candidate = Peer(**item)
                    except (TypeError, ValueError):
                        continue
                    if candidate.node_id == self.node_id:
                        continue
                    self.add_peer(candidate)
                    if candidate.node_id not in discovered:
                        discovered[candidate.node_id] = candidate
                        progressed = True

            candidates = sorted(
                discovered.values(),
                key=lambda p: xor_distance(p.node_id, target_id),
            )[:count]
            if not progressed:
                break

        return candidates

    async def join(self, bootstrap_peer):
        """Join a network through a bootstrap peer and perform iterative discovery."""
        self.add_peer(bootstrap_peer)
        joining_info = {
            "node_id": self.node_id,
            "host": self.node.host,
            "port": self.node.port,
        }
        await self.find_node(self.node_id, joining_peer=joining_info, max_rounds=4)
        return True

    def _set_local(self, key, value, ttl=DEFAULT_STORAGE_TTL, publisher=None):
        now = time.time()
        effective_ttl = DEFAULT_STORAGE_TTL if ttl is None else float(ttl)
        expires_at = now + effective_ttl if effective_ttl > 0 else None
        self.storage[key] = value
        self._storage_meta[key] = {
            "stored_at": now,
            "ttl": effective_ttl,
            "expires_at": expires_at,
            "publisher": publisher or self.node_id,
        }

    def _is_expired(self, key):
        meta = self._storage_meta.get(key)
        if meta is None:
            return False
        expires_at = meta.get("expires_at")
        return expires_at is not None and time.time() >= expires_at

    def cleanup_expired(self):
        """Remove expired keys from local DHT storage."""
        expired = [key for key in list(self.storage.keys()) if self._is_expired(key)]
        for key in expired:
            self.storage.pop(key, None)
            self._storage_meta.pop(key, None)
        return len(expired)

    async def handle_message(self, message):
        """Process incoming DHT messages."""
        message_type = message["type"]
        payload = message.get("payload")
        if not isinstance(payload, dict):
            return create_message(
                "error",
                self.node_id,
                {"error": "DHT payload must be a JSON object"},
                auth_token=getattr(self.node, "auth_token", None),
            )

        auth_token = getattr(self.node, "auth_token", None)

        if message_type == "ping":
            return create_message(
                "pong",
                self.node_id,
                {"status": "alive", "timestamp": time.time()},
                auth_token=auth_token,
            )

        if message_type == "find_node":
            joining_peer = payload.get("joining_peer")

            if joining_peer:
                try:
                    peer = Peer(**joining_peer)
                    await self.add_or_refresh_peer(peer)
                except (TypeError, ValueError) as exc:
                    return create_message(
                        "error",
                        self.node_id,
                        {"error": f"Invalid joining_peer: {exc}"},
                        auth_token=auth_token,
                    )

            target = payload.get("target", self.node_id)
            try:
                peers = self.routing_table.find_closest(target)
            except (TypeError, ValueError) as exc:
                return create_message(
                    "error",
                    self.node_id,
                    {"error": f"Invalid target ID: {exc}"},
                    auth_token=auth_token,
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
                auth_token=auth_token,
            )

        if message_type == "store":
            key = payload.get("key")
            if not isinstance(key, str) or not key:
                return create_message(
                    "error",
                    self.node_id,
                    {"error": "DHT store key must be a non-empty string"},
                    auth_token=auth_token,
                )
            ttl = payload.get("ttl", DEFAULT_STORAGE_TTL)
            try:
                if ttl is not None and (isinstance(ttl, bool) or not isinstance(ttl, (int, float)) or ttl <= 0):
                    raise ValueError("ttl must be a positive number")
            except ValueError as exc:
                return create_message(
                    "error",
                    self.node_id,
                    {"error": str(exc)},
                    auth_token=auth_token,
                )

            self._set_local(key, payload.get("value"), ttl=ttl, publisher=message.get("sender"))

            return create_message(
                "store_response",
                self.node_id,
                {"status": "stored"},
                auth_token=auth_token,
            )

        if message_type == "find_value":
            key = payload.get("key")
            if not isinstance(key, str) or not key:
                return create_message(
                    "error",
                    self.node_id,
                    {"error": "DHT find_value key must be a non-empty string"},
                    auth_token=auth_token,
                )
            if key in self.storage and self._is_expired(key):
                self.storage.pop(key, None)
                self._storage_meta.pop(key, None)

            return create_message(
                "find_value_response",
                self.node_id,
                {
                    "value": self.storage.get(key),
                    "peers": [
                        {"node_id": peer.node_id, "host": peer.host, "port": peer.port}
                        for peer in self.routing_table.find_closest(generate_node_id(key))
                    ],
                },
                auth_token=auth_token,
            )

        return create_message(
            "error",
            self.node_id,
            {"error": "Unsupported DHT message"},
            auth_token=auth_token,
        )

    async def store(self, key, value, ttl=DEFAULT_STORAGE_TTL, replication_factor=DEFAULT_REPLICATION_FACTOR):
        """Store data locally and replicate to the closest Kademlia peers."""
        if not isinstance(key, str) or not key:
            raise ValueError("key must be a non-empty string")
        self._set_local(key, value, ttl=ttl, publisher=self.node_id)
        target = generate_node_id(key)

        closest = await self.find_node(target, max_rounds=2, count=max(replication_factor * 2, 6))
        if not closest:
            closest = self.routing_table.find_closest(target, count=replication_factor)

        replicated = 0
        for peer in closest:
            if replicated >= replication_factor:
                break
            try:
                await self._send_request(
                    peer,
                    "store",
                    {"key": key, "value": value, "ttl": ttl},
                )
                replicated += 1
            except (OSError, asyncio.TimeoutError, ConnectionError, ValueError):
                continue

        return True

    async def find_value(self, key):
        """Find data locally or iteratively through known peers."""
        if not isinstance(key, str) or not key:
            raise ValueError("key must be a non-empty string")

        if key in self.storage:
            if self._is_expired(key):
                self.storage.pop(key, None)
                self._storage_meta.pop(key, None)
            else:
                return self.storage[key]

        target = generate_node_id(key)
        candidates = self.routing_table.find_closest(target)
        queried = set()

        for _ in range(4):
            pending = [p for p in candidates if p.node_id not in queried][:ALPHA]
            if not pending:
                break

            next_candidates = []
            for peer in pending:
                queried.add(peer.node_id)
                try:
                    response = await self._send_request(peer, "find_value", {"key": key})
                    if response.get("type") != "find_value_response":
                        continue
                    value = response.get("payload", {}).get("value")
                    if value is not None:
                        self._set_local(key, value)
                        return value
                    for item in response.get("payload", {}).get("peers", []):
                        try:
                            candidate = Peer(**item)
                        except (TypeError, ValueError):
                            continue
                        if candidate.node_id != self.node_id and candidate.node_id not in queried:
                            self.add_peer(candidate)
                            next_candidates.append(candidate)
                except (OSError, asyncio.TimeoutError, ConnectionError, ValueError):
                    continue

            next_candidates.sort(key=lambda p: xor_distance(p.node_id, target))
            candidates = next_candidates

        return None

    async def refresh_stale_buckets(self, refresh_interval=BUCKET_REFRESH_INTERVAL):
        """Refresh any populated routing buckets older than refresh_interval."""
        stale = self.routing_table.get_stale_buckets(refresh_interval=refresh_interval)
        refreshed = 0
        for bucket_idx in stale[:3]:
            # Construct a random 256-bit target falling inside bucket_idx
            bit = 1 << bucket_idx
            low_mask = bit - 1
            rand_low = int.from_bytes(os.urandom(32), "big") & low_mask
            target = self.routing_table.local_id ^ (bit | rand_low)
            await self.find_node(target, max_rounds=2)
            self.routing_table.bucket_last_updated[bucket_idx] = time.time()
            refreshed += 1
        return refreshed

    async def republish_local_values(self):
        """Re-replicate locally published keys that have not expired."""
        self.cleanup_expired()
        republished = 0
        for key, value in list(self.storage.items()):
            meta = self._storage_meta.get(key)
            if meta and meta.get("publisher") == self.node_id:
                remaining_ttl = (
                    max(1.0, meta["expires_at"] - time.time())
                    if meta.get("expires_at") is not None
                    else DEFAULT_STORAGE_TTL
                )
                await self.store(key, value, ttl=remaining_ttl)
                republished += 1
        return republished

    def get_stats(self):
        """Return DHT routing and storage telemetry."""
        self.cleanup_expired()
        return {
            **self.routing_table.stats(),
            "stored_keys": len(self.storage),
        }
