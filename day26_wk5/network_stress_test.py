
import asyncio
import sys
import time
from pathlib import Path


DAY5_DIR = Path(__file__).resolve().parents[1] / "day5_wk1"

if str(DAY5_DIR) not in sys.path:
    sys.path.insert(0, str(DAY5_DIR))

from framing import read_msg, write_msg
from security import sign, verify


class NetworkStressTest:
    def __init__(
        self,
        nodes,
        requests_per_node=100,
        max_concurrency=50,
        timeout=5
    ):
        if not nodes:
            raise ValueError("At least one node is required")

        if not isinstance(requests_per_node, int) or isinstance(requests_per_node, bool) or requests_per_node <= 0:
            raise ValueError("requests_per_node must be a positive integer")

        if not isinstance(max_concurrency, int) or isinstance(max_concurrency, bool) or max_concurrency <= 0:
            raise ValueError("max_concurrency must be a positive integer")

        if timeout <= 0:
            raise ValueError("timeout must be positive")

        self.nodes = nodes
        self.requests_per_node = requests_per_node
        self.max_concurrency = max_concurrency
        self.timeout = timeout
        self.results = {}

    async def send_request(self, host, port, semaphore, results):
        async with semaphore:
            started = time.perf_counter()
            writer = None

            try:
                reader, writer = await asyncio.wait_for(
                    asyncio.open_connection(host, port),
                    timeout=self.timeout
                )

                await asyncio.wait_for(
                    write_msg(writer, sign({"type": "HELLO"})),
                    timeout=self.timeout
                )

                response = await asyncio.wait_for(
                    read_msg(reader),
                    timeout=self.timeout
                )

                if not verify(response):
                    raise ConnectionError("Invalid response signature")

                if response.get("type") != "HELLO_ACK":
                    raise ConnectionError("Unexpected MeshWeaver response")

                elapsed = time.perf_counter() - started

                results["successful_requests"] += 1
                results["response_times"].append(elapsed)

            except (OSError, asyncio.TimeoutError, ConnectionError, ValueError):
                results["failed_requests"] += 1

            finally:
                if writer is not None:
                    writer.close()
                    try:
                        await writer.wait_closed()
                    except OSError:
                        pass

                results["total_requests"] += 1

    async def run(self):
        results = {
            "total_requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "response_times": [],
        }

        semaphore = asyncio.Semaphore(self.max_concurrency)
        started = time.perf_counter()

        tasks = [
            self.send_request(host, port, semaphore, results)
            for host, port in self.nodes
            for _ in range(self.requests_per_node)
        ]

        await asyncio.gather(*tasks)

        elapsed = time.perf_counter() - started
        successful = results["successful_requests"]
        total = results["total_requests"]
        times = results["response_times"]

        self.results = {
            **results,
            "duration_seconds": round(elapsed, 3),
            "success_rate": round(successful / total * 100, 2),
            "average_response_ms": round(
                sum(times) / len(times) * 1000, 2
            ) if times else 0,
            "requests_per_second": round(
                total / elapsed, 2
            ) if elapsed else 0,
        }

        return self.results
