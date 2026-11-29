"""Day 19 live demonstration of multi-worker task distribution."""

import asyncio

from meshweaver.broker import start_worker
from meshweaver.worker_pool import WorkerPool


async def square(number):
    await asyncio.sleep(0.1)
    return number * number


async def main():
    print("\n========== MeshWeaver Multi-Worker Demo ==========\n")

    pool = WorkerPool()
    workers = []
    ports = []

    try:
        print("1. Starting three workers")

        for index in range(3):
            transport, worker = await start_worker(port=0)

            workers.append((transport, worker))

            port = transport.get_extra_info("sockname")[1]
            ports.append(port)

            await pool.add_worker(port)

            print(f"Worker {index + 1} registered: {port}")

        print("\n2. Worker health checks")

        health = await pool.check_workers()

        for index, port in enumerate(ports, 1):
            print(f"Worker {index}: {health[port]}")

        assert all(health.values())

        print("\n3. Concurrent task distribution")

        results = await asyncio.gather(
            *(
                pool.submit(
                    square,
                    number,
                    timeout=5.0,
                )
                for number in range(1, 10)
            )
        )

        print("Task results:", results)

        assert results == [
            1, 4, 9, 16, 25, 36, 49, 64, 81
        ]

        print("\n4. Round-robin distribution metrics")

        stats = pool.get_worker_stats()

        for index, port in enumerate(ports, 1):
            print(f"\nWorker {index} | Port: {port}")

            for key, value in stats[port].items():
                print(f"{key}: {value}")

            assert stats[port]["assigned"] == 3
            assert stats[port]["successful"] == 3

        print("\n5. Unavailable worker handling")

        _, first_worker = workers[0]

        await first_worker.shutdown()

        await asyncio.sleep(0.05)

        health = await pool.check_workers(timeout=0.5)

        for index, port in enumerate(ports, 1):
            print(f"Worker {index}: {health[port]}")

        assert health[ports[0]] is False
        assert health[ports[1]] is True
        assert health[ports[2]] is True

        print("\n6. Task distribution to remaining workers")

        results = await asyncio.gather(
            pool.submit(square, 10),
            pool.submit(square, 11),
        )

        print("Task results:", results)

        assert results == [100, 121]

        print("\n7. Final worker statistics")

        stats = pool.get_worker_stats()

        for index, port in enumerate(ports, 1):
            print(f"Worker {index}: {stats[port]}")

        assert stats[ports[0]]["assigned"] == 3
        assert stats[ports[1]]["assigned"] == 4
        assert stats[ports[2]]["assigned"] == 4

        print(
            "Total assigned:",
            sum(s["assigned"] for s in stats.values())
        )

        print(
            "Total successful:",
            sum(s["successful"] for s in stats.values())
        )

        print(
            "Total pending:",
            sum(s["pending"] for s in stats.values())
        )

    finally:
        try:
            await pool.close()
        finally:
            for transport, worker in workers:
                await worker.shutdown(cancel_pending=True)

    print("\n8. Resource cleanup")

    print("Worker pool closed:", pool.closed)

    print(
        "All workers stopped:",
        all(
            worker.get_shutdown_status()["completed"]
            for _, worker in workers
        )
    )

    print("\n========== Multi-Worker Demo Completed ==========\n")


if __name__ == "__main__":
    asyncio.run(main())
