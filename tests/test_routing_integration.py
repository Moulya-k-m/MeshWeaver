
import asyncio

from meshweaver.node import MeshNode
from meshweaver.peer import Peer


def test_two_nodes_exchange_resource_updates():
    async def run():
        node_a = MeshNode(node_id="node-A", port=0)
        node_b = MeshNode(node_id="node-B", port=0)

        try:
            await node_a.start()
            await node_b.start()

            port_a = node_a.server.sockets[0].getsockname()[1]
            port_b = node_b.server.sockets[0].getsockname()[1]

            node_a.add_peer(Peer("node-B", "127.0.0.1", port_b))
            node_b.add_peer(Peer("node-A", "127.0.0.1", port_a))

            await node_b.broadcast_resource_update()

            assert "node-B" in node_a.scheduler.peer_loads

            load = node_a.scheduler.peer_loads["node-B"]

            assert 0 <= load["cpu_percent"] <= 100
            assert 0 <= load["memory_percent"] <= 100

        finally:
            await node_a.stop()
            await node_b.stop()

    asyncio.run(run())


def test_node_routes_task_to_remote_peer():
    async def run():
        node_a = MeshNode(node_id="node-A", port=0)
        node_b = MeshNode(node_id="node-B", port=0)

        try:
            await node_a.start()
            await node_b.start()

            port_b = node_b.server.sockets[0].getsockname()[1]

            node_a.add_peer(Peer("node-B", "127.0.0.1", port_b))

            # Simulate a resource report from node B.
            node_a.scheduler.update_peer_load(
                "node-B",
                cpu_percent=15,
                memory_percent=40
            )

            result = await node_a.route_task({
                "operation": "add",
                "args": [10, 20, 30]
            })

            assert result == 60

        finally:
            await node_a.stop()
            await node_b.stop()

    asyncio.run(run())


def test_scheduler_routes_to_lowest_load_remote_peer():
    async def run():
        node_a = MeshNode(node_id="node-A", port=0)
        node_b = MeshNode(node_id="node-B", port=0)
        node_c = MeshNode(node_id="node-C", port=0)

        try:
            await node_a.start()
            await node_b.start()
            await node_c.start()

            port_b = node_b.server.sockets[0].getsockname()[1]
            port_c = node_c.server.sockets[0].getsockname()[1]

            node_a.add_peer(Peer("node-B", "127.0.0.1", port_b))
            node_a.add_peer(Peer("node-C", "127.0.0.1", port_c))

            node_a.scheduler.update_peer_load(
                "node-B", 75, 50
            )
            node_a.scheduler.update_peer_load(
                "node-C", 10, 30
            )

            result = await node_a.route_task({
                "operation": "multiply",
                "args": [5, 4]
            })

            assert result == 20

        finally:
            await node_a.stop()
            await node_b.stop()
            await node_c.stop()

    asyncio.run(run())
