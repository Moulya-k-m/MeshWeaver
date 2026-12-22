"""Advanced DHT tests: iterative find_node, LRU eviction, TTL expiration, and 3-node lookup."""
import asyncio
import time

from meshweaver import MeshNode, Peer
from meshweaver.dht import RoutingTable, sha1_node_id


def test_sha1_helper_produces_160_bit_int():
    val = sha1_node_id("node-1")
    assert isinstance(val, int)
    assert 0 < val < 2**160


def test_dht_ttl_expiration_and_cleanup():
    async def scenario():
        node = MeshNode(port=0, node_id="ttl-node")
        await node.start()
        try:
            await node.dht.store("ephemeral", {"k": 1}, ttl=0.05)
            assert await node.dht.find_value("ephemeral") == {"k": 1}
            await asyncio.sleep(0.08)
            assert await node.dht.find_value("ephemeral") is None
            assert "ephemeral" not in node.dht.storage
        finally:
            await node.stop()

    asyncio.run(scenario())


def test_dht_iterative_find_node_and_full_bucket_eviction():
    async def scenario():
        node_a = MeshNode(port=0, node_id="dht-A")
        node_b = MeshNode(port=0, node_id="dht-B")
        node_c = MeshNode(port=0, node_id="dht-C")

        try:
            await node_a.start()
            await node_b.start()
            await node_c.start()

            await node_b.join_network("127.0.0.1", node_a.port, "dht-A")
            await node_c.join_network("127.0.0.1", node_a.port, "dht-A")

            # Store on C, retrieve from B via multi-node DHT
            await node_c.dht.store("cluster-key", {"owner": "dht-C"}, ttl=60)
            found = await node_b.dht.find_value("cluster-key")
            assert found == {"owner": "dht-C"}

            stats = node_b.dht.get_stats()
            assert stats["total_peers"] >= 2
            assert stats["stored_keys"] >= 1

            # Test full bucket LRU eviction when LRU peer is unreachable
            node_b.dht.routing_table = RoutingTable("dht-B", bucket_size=1)
            dead_peer = Peer("dead-peer-same-bucket", "127.0.0.1", 65432)
            idx = node_b.dht.routing_table.bucket_index(dead_peer.node_id)
            candidate_id = next(
                f"live-{i}"
                for i in range(5000)
                if node_b.dht.routing_table.bucket_index(f"live-{i}") == idx
            )
            live_peer = Peer(candidate_id, "127.0.0.1", node_c.port)
            assert node_b.dht.routing_table.add_peer(dead_peer) is True
            replaced = await node_b.dht.add_or_refresh_peer(live_peer)
            assert replaced is True
            assert node_b.dht.routing_table.get_peer(candidate_id) == live_peer
            assert node_b.dht.routing_table.get_peer("dead-peer-same-bucket") is None
        finally:
            await node_c.stop()
            await node_b.stop()
            await node_a.stop()

    asyncio.run(scenario())


def test_routing_table_stale_buckets_and_refresh():
    table = RoutingTable("root-node")
    peer = Peer("peer-1", "127.0.0.1", 9001)
    table.add_peer(peer)
    idx = table.bucket_index("peer-1")
    table.bucket_last_updated[idx] = time.time() - 120
    stale = table.get_stale_buckets(refresh_interval=60)
    assert idx in stale
