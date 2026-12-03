"""MeshWeaver Day 23 failure threshold demonstration."""

import asyncio

from meshweaver.broker import start_worker
from meshweaver.worker_pool import WorkerPool


def square(number):
    return number * number


async def main():

    print("=" * 65)
    print("MESHWEAVER - DAY 23")
    print("CONSECUTIVE WORKER FAILURE THRESHOLDS")
    print("=" * 65)

    pool = WorkerPool(
        strategy="least_loaded",
        failure_threshold=3,
        backoff_initial=0.2,
        backoff_max=0.8,
    )

    workers = []
    successful_tasks = 0

    try:

        print("\nPHASE 1: Worker registration")

        for _ in range(2):

            transport, worker = await start_worker(port=0)

            workers.append(worker)

            port = transport.get_extra_info(
                "sockname"
            )[1]

            await pool.add_worker(port)

        ports = list(pool.workers)
        first_port, second_port = ports

        print("Registered workers:", ports)
        print("Failure threshold:", pool.failure_threshold)

        health = await pool.check_workers(timeout=0.3)

        print("Initial health:", health)

        assert all(health.values())

        print("\nPHASE 2: Initial task execution")

        results = await asyncio.gather(
            *[
                pool.submit(square, number)
                for number in range(1, 5)
            ]
        )

        print("Initial results:", results)

        assert results == [1, 4, 9, 16]

        successful_tasks += len(results)

        print("\nPHASE 3: Simulated worker failure")

        await workers[0].shutdown(
            cancel_pending=True
        )

        print("Stopped worker:", first_port)

        for attempt in range(1, 4):

            print(
                f"\nHealth check failure {attempt}/3"
            )

            health = await pool.check_workers(
                timeout=0.3
            )

            status = pool.get_failure_status()[
                first_port
            ]

            print("Worker health:", health)
            print("Failure status:", status)

            assert (
                status["consecutive_failures"]
                == attempt
            )

            assert health[second_port] is True

            if attempt < 3:

                assert health[first_port] is True
                assert status["suspect"] is True

                print(
                    "Worker remains eligible "
                    "but is marked suspect."
                )

            else:

                assert health[first_port] is False
                assert status["suspect"] is False

                print(
                    "Failure threshold reached. "
                    "Worker is unavailable."
                )

        assert pool.unavailable_events == 1

        print("\nPHASE 4: Reconnection cooldown")

        before = pool.get_failure_status()[
            first_port
        ]["consecutive_failures"]

        await pool.check_workers(timeout=0.3)

        after = pool.get_failure_status()[
            first_port
        ]["consecutive_failures"]

        print("Failures before cooldown:", before)
        print("Failures after cooldown:", after)

        assert before == after

        print("Cooldown does not count as a failure.")

        print("\nPHASE 5: Healthy worker execution")

        results = await asyncio.gather(
            pool.submit(square, 5),
            pool.submit(square, 6),
        )

        print("Healthy worker results:", results)

        assert results == [25, 36]

        successful_tasks += len(results)

        print("\nPHASE 6: Worker recovery")

        _, recovered_worker = await start_worker(
            port=first_port
        )

        workers.append(recovered_worker)

        print("Restarted worker:", first_port)

        for _ in range(10):

            retry_in = pool.get_reconnection_status()[
                first_port
            ]["retry_in"]

            await asyncio.sleep(retry_in + 0.05)

            health = await pool.check_workers(
                timeout=0.3
            )

            if health[first_port] is True:
                break

        assert health[first_port] is True

        recovered_status = pool.get_failure_status()[
            first_port
        ]

        print("Recovered health:", health)
        print("Recovered status:", recovered_status)

        assert (
            recovered_status["consecutive_failures"]
            == 0
        )

        assert (
            recovered_status["total_health_failures"]
            >= 3
        )

        assert recovered_status["suspect"] is False

        assert pool.recovery_events == 1

        print("\nPHASE 7: Post-recovery execution")

        results = await asyncio.gather(
            *[
                pool.submit(square, number)
                for number in range(7, 11)
            ]
        )

        print("Post-recovery results:", results)

        assert results == [49, 64, 81, 100]

        successful_tasks += len(results)

        print("\nPHASE 8: Final statistics")

        print("Worker statistics:")

        for port, status in pool.get_worker_stats().items():

            print(port, status)

            assert status["failed"] == 0
            assert status["pending"] == 0

        print(
            "\nFailure statistics:",
            pool.get_failure_status(),
        )

        print(
            "\nMonitoring statistics:",
            pool.get_monitoring_status(),
        )

        print("\nTotal successful tasks:", successful_tasks)

        assert successful_tasks == 10

        print("\nAll demonstration assertions passed.")

    finally:

        print("\nPHASE 9: Graceful shutdown")

        await pool.close()

        for worker in workers:

            await worker.shutdown(
                cancel_pending=True
            )

        print("Pool closed:", pool.closed)
        print("Worker shutdown completed.")

    print("\nDAY 23 DEMONSTRATION COMPLETED")
    print("=" * 65)


if __name__ == "__main__":

    asyncio.run(main())
