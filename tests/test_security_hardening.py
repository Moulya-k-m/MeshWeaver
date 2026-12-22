"""Security validation tests: wire framing, auth tokens, API keys, and unsafe inputs."""
import asyncio
import pytest
from fastapi.testclient import TestClient

from meshweaver import MeshClient, MeshNode
from meshweaver.api import create_app
from meshweaver.protocol import create_message, decode_message, encode_message
from meshweaver.serialization import MAX_MESSAGE_BYTES, deserialize, serialize


def test_serialization_rejects_nan_and_invalid_utf8():
    with pytest.raises(ValueError):
        serialize({"x": float("nan")})
    with pytest.raises(ValueError):
        deserialize('{"x": NaN}')
    with pytest.raises(ValueError, match="UTF-8"):
        deserialize(b"\xff\xfe\xfd")


def test_register_task_rejects_private_or_dunder_names():
    node = MeshNode()
    with pytest.raises(ValueError):
        node.register_task("__import__", lambda x: x)
    with pytest.raises(ValueError):
        node.register_task("_internal", lambda x: x)


def test_hmac_auth_token_enforced_across_nodes():
    async def scenario():
        worker = MeshNode(port=0, node_id="sec-worker", auth_token="cluster-secret")
        authed_client = MeshNode(port=0, node_id="sec-client", auth_token="cluster-secret")

        try:
            await worker.start()
            await authed_client.start()

            await authed_client.join_network("127.0.0.1", worker.port, "sec-worker")
            authed_client.scheduler.update_peer_load("sec-worker", 10, 10)
            assert await authed_client.submit_task("add", [3, 4]) == 7

            # Unsigned client must receive an error response instead of executing task
            rogue = MeshClient("127.0.0.1", worker.port)
            await rogue.connect()
            await rogue.send(create_message("task", "rogue", {"operation": "add", "args": [1, 2]}))
            reply = await rogue.receive()
            assert reply["type"] == "error"
            assert "signature" in reply["payload"]["error"].lower()
            await rogue.close()
        finally:
            await authed_client.stop()
            await worker.stop()

    asyncio.run(scenario())


def test_oversized_tcp_payload_rejected_cleanly():
    async def scenario():
        worker = MeshNode(port=0, node_id="limit-worker")
        await worker.start()
        try:
            reader, writer = await asyncio.open_connection("127.0.0.1", worker.port)
            oversized = b'{"version":1,"type":"chat","id":"1","sender":"x","payload":"' + (b"a" * (MAX_MESSAGE_BYTES + 100)) + b'"}\n'
            writer.write(oversized)
            await writer.drain()
            resp = await asyncio.wait_for(reader.readline(), timeout=3)
            decoded = decode_message(resp.decode("utf-8").strip())
            assert decoded["type"] == "error"
            assert "1 MiB" in decoded["payload"]["error"]
            writer.close()
            await writer.wait_closed()
        finally:
            await worker.stop()

    asyncio.run(scenario())


def test_control_api_optional_api_key():
    node = MeshNode(node_id="api-sec-node")
    client = TestClient(create_app(node, api_key="secret-key"))
    assert client.get("/health").status_code == 401
    assert client.get("/health", headers={"X-API-Key": "wrong"}).status_code == 401
    ok = client.get("/health", headers={"X-API-Key": "secret-key"})
    assert ok.status_code == 200
    assert ok.json()["node_id"] == "api-sec-node"
