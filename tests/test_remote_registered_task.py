import asyncio
import socket

from meshweaver import MeshNode


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def test_registered_function_runs_on_remote_peer_and_is_tracked():
    async def scenario():
        worker_port, client_port = free_port(), free_port()
        worker = MeshNode(port=worker_port, node_id="custom-worker")
        client = MeshNode(port=client_port, node_id="custom-client")
        worker.register_task("triple_sum", lambda *values: sum(values) * 3)
        await worker.start()
        await client.start()
        try:
            await client.join_network("127.0.0.1", worker_port, "custom-worker")
            client.scheduler.update_peer_load("custom-worker", 5, 10)
            result = await client.submit_task("triple_sum", [2, 3, 4])
            assert result == 27
            task = client.list_tasks()[0]
            assert task["status"] == "completed"
            assert task["result"] == 27
        finally:
            await client.stop()
            await worker.stop()
    asyncio.run(scenario())


def test_unregistered_remote_function_returns_error():
    async def scenario():
        worker_port, client_port = free_port(), free_port()
        worker = MeshNode(port=worker_port, node_id="plain-worker")
        client = MeshNode(port=client_port, node_id="plain-client")
        await worker.start()
        await client.start()
        try:
            await client.join_network("127.0.0.1", worker_port, "plain-worker")
            client.scheduler.update_peer_load("plain-worker", 5, 10)
            try:
                await client.submit_task("not_registered", [1])
                assert False, "expected remote task failure"
            except RuntimeError as exc:
                assert "Unsupported operation" in str(exc)
            assert client.list_tasks()[0]["status"] == "failed"
        finally:
            await client.stop()
            await worker.stop()
    asyncio.run(scenario())
