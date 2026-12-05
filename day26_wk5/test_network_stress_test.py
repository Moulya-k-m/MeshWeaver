
import asyncio
import pytest

from day26_wk5.network_stress_test import NetworkStressTest
from day26_wk5.network_stress_test import sign, verify
from day26_wk5.network_stress_test import read_msg, write_msg


@pytest.mark.parametrize("request_count", [1, 5, 10])
def test_successful_network_connections(request_count):
    async def scenario():

        async def handle_client(reader, writer):
            try:
                request = await read_msg(reader)

                if verify(request) and request.get("type") == "HELLO":
                    response = sign({
                        "type": "HELLO_ACK",
                        "node_id": "test-node"
                    })
                    await write_msg(writer, response)

            finally:
                writer.close()
                await writer.wait_closed()

        server = await asyncio.start_server(
            handle_client, "127.0.0.1", 0
        )

        port = server.sockets[0].getsockname()[1]

        try:
            tester = NetworkStressTest(
                [("127.0.0.1", port)],
                requests_per_node=request_count
            )

            result = await tester.run()

            assert result["total_requests"] == request_count
            assert result["successful_requests"] == request_count
            assert result["failed_requests"] == 0
            assert result["success_rate"] == 100.0
            assert result["average_response_ms"] >= 0
            assert result["requests_per_second"] > 0

        finally:
            server.close()
            await server.wait_closed()

    asyncio.run(scenario())


def test_unavailable_node_records_failures():
    async def scenario():
        temporary_server = await asyncio.start_server(
            lambda r, w: None, "127.0.0.1", 0
        )

        port = temporary_server.sockets[0].getsockname()[1]

        temporary_server.close()
        await temporary_server.wait_closed()

        tester = NetworkStressTest(
            [("127.0.0.1", port)],
            requests_per_node=3
        )

        result = await tester.run()

        assert result["total_requests"] == 3
        assert result["successful_requests"] == 0
        assert result["failed_requests"] == 3
        assert result["success_rate"] == 0.0

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "kwargs",
    [
        {"nodes": []},
        {"nodes": [("127.0.0.1", 8001)], "requests_per_node": 0},
        {"nodes": [("127.0.0.1", 8001)], "max_concurrency": 0},
        {"nodes": [("127.0.0.1", 8001)], "timeout": 0},
    ]
)
def test_invalid_configuration(kwargs):
    with pytest.raises(ValueError):
        NetworkStressTest(**kwargs)


def test_repeated_runs_reset_metrics():
    async def scenario():

        async def handle_client(reader, writer):
            try:
                request = await read_msg(reader)

                if verify(request) and request.get("type") == "HELLO":
                    await write_msg(
                        writer,
                        sign({
                            "type": "HELLO_ACK",
                            "node_id": "test-node"
                        })
                    )

            finally:
                writer.close()
                await writer.wait_closed()

        server = await asyncio.start_server(
            handle_client, "127.0.0.1", 0
        )

        port = server.sockets[0].getsockname()[1]

        try:
            tester = NetworkStressTest(
                [("127.0.0.1", port)],
                requests_per_node=2
            )

            first = await tester.run()
            second = await tester.run()

            assert first["total_requests"] == 2
            assert second["total_requests"] == 2
            assert second["successful_requests"] == 2

        finally:
            server.close()
            await server.wait_closed()

    asyncio.run(scenario())
