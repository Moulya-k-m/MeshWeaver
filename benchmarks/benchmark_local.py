"""Small reproducible baseline for local arithmetic task dispatch overhead."""
import asyncio
import statistics
import time

from meshweaver import MeshNode


async def main():
    worker = MeshNode(port=18889, node_id="benchmark-worker")
    client = MeshNode(port=18888, node_id="benchmark-client")
    await worker.start()
    await client.start()
    try:
        await client.join_network("127.0.0.1", 18889, "benchmark-worker")
        # Resource update is periodic; seed the known peer for a deterministic local benchmark.
        client.scheduler.update_peer_load("benchmark-worker", 1, 1)
        samples = []
        for _ in range(100):
            start = time.perf_counter()
            await client.route_task({"operation": "add", "args": [1, 2, 3]})
            samples.append((time.perf_counter() - start) * 1000)
        print({"runs": len(samples), "mean_ms": round(statistics.mean(samples), 3),
               "median_ms": round(statistics.median(samples), 3),
               "min_ms": round(min(samples), 3), "max_ms": round(max(samples), 3)})
    finally:
        await client.stop()
        await worker.stop()


if __name__ == "__main__":
    asyncio.run(main())
