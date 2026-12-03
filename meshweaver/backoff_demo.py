"""Day 22 - Exponential Reconnection Backoff Demo."""

import asyncio

from meshweaver.broker import start_worker
from meshweaver.worker_pool import WorkerPool


def square(number):
    return number * number


async def main():
    print("\n========== MESHWEAVER DAY 22 ==========")
    print("EXPONENTIAL RECONNECTION BACKOFF DEMO")

    pool = WorkerPool(
        backoff_initial=0.2,
        backoff_max=0.8,
    )

    workers = []

    try:
        print("\nPHASE 1: STARTING WORKERS")

        for index in range(2):
            transport, worker = await start_worker(port=0)
            workers.append(worker)

            port = transport.get_extra_info(
                "sockname"
            )[1]

            await pool.add_worker(port)

            print(f"Worker {index + 1}: {port}")

        ports = list(pool.workers)
        failed_port = ports[0]
        healthy_port = ports[1]

        health = await pool.check_workers(timeout=0.2)

        assert all(health.values())

        print("\nInitial worker health:", health)

        results = await asyncio.gather(
            *(pool.submit(square, n) for n in range(1, 5))
        )

        assert results == [1, 4, 9, 16]

        print("Initial task results:", results)

        print("\nPHASE 2: SIMULATING WORKER FAILURE")

        await workers[0].shutdown()

        health = await pool.check_workers(timeout=0.2)

        assert health[failed_port] is False
        assert health[healthy_port] is True

        status = pool.get_reconnection_status()[failed_port]

        print("Initial backoff:", status)

        assert status["delay"] == 0.2

        print("\nPHASE 3: COOLDOWN VERIFICATION")

        await pool.check_workers(timeout=0.2)

        status = pool.get_reconnection_status()[failed_port]

        print("Cooldown status:", status)

        assert status["skipped"] >= 1
        assert status["attempts"] == 0

        print("Cooldown verified successfully.")

        print("\nPHASE 4: EXPONENTIAL DELAY INCREMENT")

        for expected in [0.4, 0.8, 0.8]:
            status = pool.get_reconnection_status()[
                failed_port
            ]

            await asyncio.sleep(
                status["retry_in"] + 0.05
            )

            await pool.check_workers(timeout=0.2)

            status = pool.get_reconnection_status()[
                failed_port
            ]

            print(
                f"Attempt: {status['attempts']} | "
                f"Delay: {status['delay']:.2f}s"
            )

            assert abs(
                status["delay"] - expected
            ) < 0.000001

        print("Maximum backoff verified successfully.")

        print("\nPHASE 5: HEALTHY WORKER TASK EXECUTION")

        results = await asyncio.gather(
            pool.submit(square, 5),
            pool.submit(square, 6),
        )

        assert results == [25, 36]

        print("Healthy worker results:", results)

        print("\nPHASE 6: WORKER RECOVERY")

        transport, recovered_worker = await start_worker(
            port=failed_port
        )

        workers.append(recovered_worker)

        status = pool.get_reconnection_status()[
            failed_port
        ]

        await asyncio.sleep(
            status["retry_in"] + 0.05
        )

        health = await pool.check_workers(timeout=0.5)

        assert health[failed_port] is True

        status = pool.get_reconnection_status()[
            failed_port
        ]

        print("Recovered worker status:", status)

        assert status["attempts"] == 0
        assert status["delay"] == 0.0
        assert status["retry_in"] == 0.0

        print("Backoff reset successfully.")

        print("\nPHASE 7: POST-RECOVERY TASK EXECUTION")

        results = await asyncio.gather(
            *(pool.submit(square, n) for n in range(7, 11))
        )

        assert results == [49, 64, 81, 100]

        print("Post-recovery results:", results)

        print("\nFINAL RECONNECTION STATISTICS")

        for port, status in (
            pool.get_reconnection_status().items()
        ):
            print(f"Worker {port}: {status}")

        print("\nTotal successful demo tasks: 10")
        print("All backoff assertions passed.")

    finally:
        print("\nPHASE 8: RESOURCE CLEANUP")

        try:
            await pool.close()
        finally:
            for worker in workers:
                await worker.shutdown(
                    cancel_pending=True
                )

        print("Worker pool closed:", pool.closed)
        print("Worker shutdown completed.")

    print("\nDAY 22 BACKOFF DEMO COMPLETED")


if __name__ == "__main__":
    asyncio.run(main())
