"""Performance benchmarking utilities for MeshWeaver."""

import asyncio
import math
import statistics
import time


async def benchmark_square(number):
    """Small asynchronous benchmark workload."""
    await asyncio.sleep(0.001)
    return number * number


def calculate_statistics(latencies, elapsed, total_tasks):
    """Calculate benchmark performance statistics."""

    if not math.isfinite(elapsed) or elapsed <= 0:
        raise ValueError("Elapsed time must be positive")

    if (
        isinstance(total_tasks, bool)
        or not isinstance(total_tasks, int)
        or total_tasks <= 0
    ):
        raise ValueError("Invalid task count")

    values = sorted(latencies)

    if len(values) > total_tasks:
        raise ValueError("Invalid latency count")

    if any(
        not math.isfinite(value) or value < 0
        for value in values
    ):
        raise ValueError("Invalid latency")

    successful = len(values)
    failed = total_tasks - successful

    p95 = (
        values[math.ceil(successful * 0.95) - 1]
        if values else 0.0
    )

    return {
        "total_tasks": total_tasks,
        "successful": successful,
        "failed": failed,
        "success_rate": successful / total_tasks * 100,
        "elapsed_seconds": elapsed,
        "throughput": successful / elapsed,
        "average_latency_ms": (
            statistics.mean(values) * 1000
            if values else 0.0
        ),
        "median_latency_ms": (
            statistics.median(values) * 1000
            if values else 0.0
        ),
        "p95_latency_ms": p95 * 1000,
        "minimum_latency_ms": (
            min(values) * 1000 if values else 0.0
        ),
        "maximum_latency_ms": (
            max(values) * 1000 if values else 0.0
        ),
    }


async def run_benchmark(
    pool,
    total_tasks=100,
    concurrency=12,
):
    """Execute a bounded concurrent benchmark."""

    if (
        isinstance(total_tasks, bool)
        or not isinstance(total_tasks, int)
        or not 1 <= total_tasks <= 10000
    ):
        raise ValueError("Invalid task count")

    if (
        isinstance(concurrency, bool)
        or not isinstance(concurrency, int)
        or not 1 <= concurrency <= 64
    ):
        raise ValueError("Invalid concurrency")

    semaphore = asyncio.Semaphore(concurrency)
    latencies = []
    errors = []

    async def execute(number):
        async with semaphore:
            started = time.perf_counter()

            try:
                result = await pool.submit(
                    benchmark_square,
                    number,
                    timeout=10.0,
                    retries=0,
                )

                if result != number * number:
                    raise RuntimeError(
                        "Incorrect task result"
                    )

                latencies.append(
                    time.perf_counter() - started
                )

            except Exception as exc:
                errors.append(
                    {
                        "task": number,
                        "error": str(exc),
                    }
                )

    started = time.perf_counter()

    await asyncio.gather(
        *(
            execute(number)
            for number in range(1, total_tasks + 1)
        )
    )

    elapsed = time.perf_counter() - started

    report = calculate_statistics(
        latencies,
        elapsed,
        total_tasks,
    )

    report["concurrency"] = concurrency
    report["errors"] = errors

    return report
