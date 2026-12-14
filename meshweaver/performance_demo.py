"""Live performance and stress testing demonstration."""

import asyncio
import json
import logging
import platform
import sys

from pathlib import Path
from datetime import datetime, timezone

from meshweaver.broker import start_worker
from meshweaver.worker_pool import WorkerPool
from meshweaver.performance import run_benchmark


async def run_scenario(strategy, task_count):
    pool = WorkerPool(strategy=strategy)
    workers = []

    try:
        for _ in range(3):
            transport, worker = await start_worker(
                port=0
            )

            workers.append(worker)

            port = transport.get_extra_info(
                "sockname"
            )[1]

            await pool.add_worker(port)

        health = await pool.check_workers(
            timeout=1.0
        )

        assert len(health) == 3
        assert all(health.values())

        # Warm up before measuring performance.
        warmup = await run_benchmark(
            pool,
            total_tasks=12,
            concurrency=6,
        )

        assert warmup["failed"] == 0

        before = pool.get_worker_stats()

        report = await run_benchmark(
            pool,
            total_tasks=task_count,
            concurrency=12,
        )

        after = pool.get_worker_stats()

        report["strategy"] = strategy
        report["worker_count"] = 3

        report["worker_distribution"] = {
            str(port): {
                key: stats[key] - before[port][key]
                for key in (
                    "assigned",
                    "successful",
                    "failed",
                )
            }
            for port, stats in after.items()
        }

        report["pending_tasks"] = sum(
            stats["pending"]
            for stats in after.values()
        )

        print("\n" + "=" * 65)
        print("Strategy:", strategy)
        print("Total tasks:", task_count)
        print("=" * 65)

        for key, value in report.items():
            if key == "errors":
                print("Errors:", len(value))
            elif isinstance(value, float):
                print(f"{key}: {value:.3f}")
            else:
                print(f"{key}: {value}")

        return report

    finally:
        try:
            await pool.close()
        finally:
            for worker in workers:
                await worker.shutdown(
                    cancel_pending=True
                )


async def main():
    logging.getLogger(
        "meshweaver"
    ).setLevel(logging.ERROR)

    print("=" * 65)
    print("MESHWEAVER PERFORMANCE AND STRESS TESTING")
    print("=" * 65)

    reports = []

    for strategy in (
        "round_robin",
        "least_loaded",
    ):
        for task_count in (100, 500, 1000):
            report = await run_scenario(
                strategy,
                task_count,
            )

            reports.append(report)

    total = sum(
        item["total_tasks"]
        for item in reports
    )

    successful = sum(
        item["successful"]
        for item in reports
    )

    failed = sum(
        item["failed"]
        for item in reports
    )

    print("\n" + "=" * 65)
    print("FINAL BENCHMARK SUMMARY")
    print("=" * 65)
    print("Scenarios:", len(reports))
    print("Total tasks:", total)
    print("Successful:", successful)
    print("Failed:", failed)
    print(
        f"Success rate: {successful / total * 100:.2f}%"
    )

    output = {
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "environment": {
            "platform": platform.platform(),
            "python": sys.version,
            "network": "localhost",
            "workload": "async square calculation",
            "concurrency": 12,
            "warmup_tasks_per_scenario": 12,
            "persistence_enabled": False,
        },
        "scenarios": reports,
        "summary": {
            "total_tasks": total,
            "successful": successful,
            "failed": failed,
        },
    }

    path = Path("docs/performance-results.json")

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    path.write_text(
        json.dumps(output, indent=2),
        encoding="utf-8",
    )

    print("Results saved:", path)

    assert failed == 0
    assert all(
        item["pending_tasks"] == 0
        for item in reports
    )

    assert all(
        sum(
            worker["assigned"]
            for worker in item[
                "worker_distribution"
            ].values()
        ) == item["total_tasks"]
        for item in reports
    )

    print("All benchmark assertions passed.")
    print("PERFORMANCE DEMO COMPLETED")


if __name__ == "__main__":
    asyncio.run(main())
