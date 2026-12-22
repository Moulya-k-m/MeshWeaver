"""Reproducible MeshWeaver performance benchmark suite (local, remote, and multi-worker)."""
import asyncio
import json
import statistics
import time

from meshweaver import MeshNode


def _summarize(samples_ms: list[float], elapsed_s: float) -> dict:
    sorted_s = sorted(samples_ms)
    p95_idx = min(len(sorted_s) - 1, round(0.95 * (len(sorted_s) - 1)))
    return {
        "runs": len(samples_ms),
        "total_time_ms": round(elapsed_s * 1000.0, 2),
        "throughput_ops_sec": round(len(samples_ms) / elapsed_s, 2) if elapsed_s > 0 else 0.0,
        "mean_ms": round(statistics.mean(samples_ms), 3),
        "median_ms": round(statistics.median(samples_ms), 3),
        "p95_ms": round(sorted_s[p95_idx], 3),
        "min_ms": round(min(samples_ms), 3),
        "max_ms": round(max(samples_ms), 3),
    }


async def benchmark_local_sequential(runs: int = 100) -> dict:
    node = MeshNode(port=0, node_id="bench-local")
    await node.start()
    try:
        samples = []
        t0 = time.perf_counter()
        for _ in range(runs):
            s = time.perf_counter()
            await node.submit_task("add", [1, 2, 3])
            samples.append((time.perf_counter() - s) * 1000.0)
        elapsed = time.perf_counter() - t0
        return _summarize(samples, elapsed)
    finally:
        await node.stop()


async def benchmark_remote_sequential(runs: int = 100) -> dict:
    worker = MeshNode(port=0, node_id="bench-worker")
    client = MeshNode(port=0, node_id="bench-client")
    await worker.start()
    await client.start()
    try:
        await client.join_network("127.0.0.1", worker.port, "bench-worker")
        client.scheduler.update_peer_load("bench-worker", 1, 1)
        samples = []
        t0 = time.perf_counter()
        for _ in range(runs):
            s = time.perf_counter()
            await client.route_task({"operation": "add", "args": [1, 2, 3]})
            samples.append((time.perf_counter() - s) * 1000.0)
        elapsed = time.perf_counter() - t0
        return _summarize(samples, elapsed)
    finally:
        await client.stop()
        await worker.stop()


async def benchmark_concurrent_workers(worker_count: int = 3, tasks_count: int = 90) -> dict:
    client = MeshNode(port=0, node_id="bench-coord", max_concurrent_tasks=32)
    workers = [
        MeshNode(port=0, node_id=f"bench-w{i+1}", max_concurrent_tasks=32)
        for i in range(worker_count)
    ]
    for w in workers:
        await w.start()
    await client.start()

    try:
        for idx, w in enumerate(workers):
            await client.join_network("127.0.0.1", w.port, w.get_node_id())
            client.scheduler.update_peer_load(
                w.get_node_id(),
                cpu_percent=5.0 + idx,
                memory_percent=10.0,
                max_concurrent_tasks=32,
            )

        samples = []

        async def _one(i: int):
            s = time.perf_counter()
            await client.submit_task("multiply", [i + 1, 3])
            samples.append((time.perf_counter() - s) * 1000.0)

        t0 = time.perf_counter()
        await asyncio.gather(*(_one(i) for i in range(tasks_count)))
        elapsed = time.perf_counter() - t0

        summary = _summarize(samples, elapsed)
        summary["worker_count"] = worker_count
        summary["distribution"] = client.get_task_metrics()["by_executor"]
        summary["coordinator_resources"] = client.resource_monitor.get_resource_usage()
        return summary
    finally:
        await client.stop()
        for w in workers:
            await w.stop()


async def main():
    results = {
        "local_sequential_100": await benchmark_local_sequential(100),
        "remote_sequential_100": await benchmark_remote_sequential(100),
        "concurrent_1_worker_90": await benchmark_concurrent_workers(1, 90),
        "concurrent_3_workers_90": await benchmark_concurrent_workers(3, 90),
    }
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
