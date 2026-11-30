"""Day 20 automatic worker monitoring demonstration."""

import asyncio

from meshweaver.broker import start_worker
from meshweaver.worker_pool import WorkerPool


async def square(number):
    await asyncio.sleep(0.1)
    return number * number


async def wait_until(condition, timeout=10.0):
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout

    while not condition():
        if loop.time() >= deadline:
            raise TimeoutError("Expected condition not reached")

        await asyncio.sleep(0.05)


async def main():
    print("\n========== MeshWeaver Monitoring Demo ==========")

    pool = WorkerPool()
    workers = []
    ports = []

    try:
        print("\n1. Starting three workers")

        for index in range(3):
            transport, worker = await start_worker(port=0)

            workers.append(worker)

            port = transport.get_extra_info("sockname")[1]
            ports.append(port)

            await pool.add_worker(port)

            print(f"Worker {index + 1}: {port}")

        print("\n2. Starting automatic health monitoring")

        await pool.start_monitoring(
            interval=0.2,
            timeout=0.5,
        )

        await wait_until(
            lambda: pool.get_monitoring_status()[
                "healthy_workers"
            ] == 3
        )

        print(pool.get_monitoring_status())

        print("\n3. Initial task distribution")

        results = await asyncio.gather(
            *(
                pool.submit(square, number, timeout=5.0)
                for number in range(1, 7)
            )
        )

        print("Results:", results)

        assert results == [1, 4, 9, 16, 25, 36]

        print("\n4. Simulating Worker 1 failure")

        await workers[0].shutdown()

        await wait_until(
            lambda: pool.get_worker_stats()[
                ports[0]
            ]["healthy"] is False
        )

        print("Worker 1 automatically marked unavailable")
        print(pool.get_monitoring_status())

        print("\n5. Tasks assigned to remaining workers")

        results = await asyncio.gather(
            pool.submit(square, 7, timeout=5.0),
            pool.submit(square, 8, timeout=5.0),
        )

        print("Results:", results)

        assert results == [49, 64]

        print("\n6. Restarting Worker 1")

        transport, recovered_worker = await start_worker(
            port=ports[0]
        )

        workers.append(recovered_worker)

        await wait_until(
            lambda: pool.get_worker_stats()[
                ports[0]
            ]["healthy"] is True
        )

        print("Worker 1 automatically recovered")

        status = pool.get_monitoring_status()

        print(status)

        assert status["healthy_workers"] == 3
        assert status["recovery_events"] >= 1

        print("\n7. Task distribution after recovery")

        results = await asyncio.gather(
            pool.submit(square, 9, timeout=5.0),
            pool.submit(square, 10, timeout=5.0),
            pool.submit(square, 11, timeout=5.0),
        )

        print("Results:", results)

        assert results == [81, 100, 121]

        print("\n8. Final worker statistics")

        stats = pool.get_worker_stats()

        for index, port in enumerate(ports, 1):
            print(f"Worker {index}: {stats[port]}")

        total_assigned = sum(
            item["assigned"] for item in stats.values()
        )

        total_successful = sum(
            item["successful"] for item in stats.values()
        )

        total_pending = sum(
            item["pending"] for item in stats.values()
        )

        print("Total assigned:", total_assigned)
        print("Total successful:", total_successful)
        print("Total pending:", total_pending)

        assert total_assigned == 11
        assert total_successful == 11
        assert total_pending == 0

        print("\n9. Stopping automatic monitoring")

        await pool.stop_monitoring()

        print("Monitoring active:",
              pool.get_monitoring_status()["active"])

        assert not pool.get_monitoring_status()["active"]

    finally:
        try:
            await pool.close()
        finally:
            for worker in workers:
                await worker.shutdown(cancel_pending=True)

    print("\n10. Resource cleanup")

    print("Worker pool closed:", pool.closed)

    print(
        "All workers stopped:",
        all(
            worker.get_shutdown_status()["completed"]
            for worker in workers
        ),
    )

    print("\n========== Monitoring Demo Completed ==========")


if __name__ == "__main__":
    asyncio.run(main())
