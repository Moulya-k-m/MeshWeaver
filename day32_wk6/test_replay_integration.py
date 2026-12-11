import asyncio
import os
from xml.dom import Node


import sys
from pathlib import Path

os.environ.setdefault("MESHWEAVER_SECRET", "test-secret")

# Add Day 5 module directory to Python's import path.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "day5_wk1"))

from day5_wk1.node import Node
from day5_wk1.security import sign
from day5_wk1.framing import write_msg, read_msg

def test_replayed_message_is_rejected():
    async def run_test():
        node = Node(
            "TEST_NODE",
            9999,
            journal_path="test_replay_tasks.jsonl"
        )

        handled_requests = []

        async def fake_handle_request(req):
            handled_requests.append(req)
            return {"type": "SUCCESS"}

        node.handle_request = fake_handle_request

        server = await asyncio.start_server(
            node.handle_client,
            "127.0.0.1",
            0
        )

        port = server.sockets[0].getsockname()[1]

        try:
            reader, writer = await asyncio.open_connection(
                "127.0.0.1",
                port
            )

            message = sign({"type": "PING"})

            await write_msg(writer, message)
            response = await read_msg(reader)

            assert response["type"] == "SUCCESS"
            assert len(handled_requests) == 1

            # Send the exact same signed message again.
            await write_msg(writer, message)

            # The server should close the connection.
            try:
                await asyncio.wait_for(
                    read_msg(reader),
                    timeout=2
                )
                assert False, "Replayed message was accepted"
            except (asyncio.IncompleteReadError, ConnectionError):
                pass

            assert len(handled_requests) == 1

            writer.close()
            await writer.wait_closed()

        finally:
            server.close()
            await server.wait_closed()
            node.store.close()

    asyncio.run(run_test())
