"""Live demonstration of load-aware task scheduling."""

import asyncio

from meshweaver.broker import start_worker
from meshweaver.worker_pool import WorkerPool


async def calculate_square(number, delay=0.1):
    await asyncio.sleep(delay)
    return number * number


def print_status(pool, heading):
    print("\n" + "=" * 60)
    print(heading)
    print("=" * 60)

    status = pool.get_scheduling_status()

    print("Strategy:", status["strategy"])
    print("Healthy workers:", status["healthy_workers"])
    print("Total pending:", status["total_pending"])
    print("Minimum load:", status["minimum_healthy_load"])
    print("Maximum load:", status["maximum_healthy_load"])

    for port, stats in pool.get_worker_stats().items():
        print(
            f"Worker {port} | "
            f"Healthy={stats['healthy']} | "
            f"Assigned={stats['assigned']} | "
            f"Successful={stats['successful']} | "
            f"Failed={stats['failed']} | "
            f"Pending={stats['pending']}"
        )


async def main():
    pool = WorkerPool(strategy="round_robin")
    workers = []
    active_tasks = []

    print("=" * 60)
    print("MESHWEAVER - DAY 21 SCHEDULING DEMO")
    print("=" * 60)

    try:
        for index in range(3):
            transport, worker = await start_worker(port=0)

            port = transport.get_extra_info("sockname")[1]

            workers.append((transport, worker, port))

            await pool.add_worker(port)

            print(f"Worker {index + 1} started: {port}")

        health = await pool.check_workers(timeout=0.5)

        assert all(health.values())

        print_status(pool, "INITIAL WORKER STATUS")

        print("\nPHASE 1: ROUND-ROBIN SCHEDULING")

        results = [
            await pool.submit(calculate_square, number)
            for number in range(1, 7)
        ]

        print("Results:", results)

        assert results == [1, 4, 9, 16, 25, 36]

        stats = pool.get_worker_stats()

        assert all(
            entry["assigned"] == 2
            for entry in stats.values()
        )

        print_status(pool, "ROUND-ROBIN DISTRIBUTION")

        print("\nPHASE 2: SWITCH TO LEAST-LOADED")

        changed = await pool.set_scheduling_strategy(
            "least_loaded"
        )

        assert changed is True

        print("Strategy switched successfully.")

        slow_task = asyncio.create_task(
            pool.submit(calculate_square, 7, 1.5)
        )

        active_tasks.append(slow_task)

        await asyncio.sleep(0)

        busy_port = next(
            port
            for port, stats in pool.get_worker_stats().items()
            if stats["pending"] == 1
        )

        print("Busy worker:", busy_port)

        print_status(pool, "WORKLOAD BEFORE NEW TASKS")

        fast_tasks = [
            asyncio.create_task(
                pool.submit(
                    calculate_square,
                    number,
                    0.1,
                )
            )
            for number in range(8, 10)
        ]

        active_tasks.extend(fast_tasks)

        await asyncio.sleep(0)

        print_status(pool, "LOAD-AWARE TASK DISTRIBUTION")

        assert pool.get_worker_stats()[busy_port]["assigned"] == 3

        fast_results = await asyncio.gather(*fast_tasks)

        assert fast_results == [64, 81]

        print("Fast task results:", fast_results)

        slow_result = await slow_task

        assert slow_result == 49

        print("Slow task result:", slow_result)

        print_status(pool, "AFTER LOAD-AWARE EXECUTION")

        print("\nPHASE 3: UNAVAILABLE WORKER EXCLUSION")

        _, stopped_worker, stopped_port = workers[0]

        await stopped_worker.shutdown(cancel_pending=True)

        health = await pool.check_workers(timeout=0.5)

        assert health[stopped_port] is False

        previous = pool.get_worker_stats()[stopped_port][
            "assigned"
        ]

        results = await asyncio.gather(
            *[
                pool.submit(calculate_square, number)
                for number in range(10, 13)
            ]
        )

        assert results == [100, 121, 144]

        assert (
            pool.get_worker_stats()[stopped_port]["assigned"]
            == previous
        )

        print("Results:", results)
        print("Unavailable worker excluded successfully.")

        print_status(pool, "FINAL SCHEDULING STATISTICS")

        stats = pool.get_worker_stats()

        total_assigned = sum(
            entry["assigned"]
            for entry in stats.values()
        )

        total_successful = sum(
            entry["successful"]
            for entry in stats.values()
        )

        total_pending = sum(
            entry["pending"]
            for entry in stats.values()
        )

        assert total_assigned == 12
        assert total_successful == 12
        assert total_pending == 0

        print("\nTotal assigned:", total_assigned)
        print("Total successful:", total_successful)
        print("Total pending:", total_pending)

    finally:
        if active_tasks:
            await asyncio.gather(
                *active_tasks,
                return_exceptions=True,
            )

        try:
            await pool.close()
        finally:
            for transport, worker, port in workers:
                await worker.shutdown(cancel_pending=True)

    print("\nWorker pool closed:", pool.closed)
    print("Worker shutdown completed.")
    print("DAY 21 SCHEDULING DEMO COMPLETED")


if __name__ == "__main__":
    asyncio.run(main())
