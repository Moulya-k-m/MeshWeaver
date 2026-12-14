"""Final integrated demonstration of MeshWeaver."""

import asyncio
import json
import tempfile

from pathlib import Path

from meshweaver.broker import start_worker
from meshweaver.worker_pool import WorkerPool
from meshweaver.discovery import register_discovered_workers
from meshweaver.performance import run_benchmark


async def square(number):
    await asyncio.sleep(0.01)
    return number * number


async def failing_task():
    raise ValueError("Intentional final demo failure")


async def main():
    print("=" * 65)
    print("MESHWEAVER - FINAL PROJECT DEMONSTRATION")
    print("=" * 65)

    workers = []

    with tempfile.TemporaryDirectory() as directory:
        database = str(
            Path(directory) / "meshweaver.db"
        )

        pool = WorkerPool(
            strategy="round_robin",
            history_limit=5,
            database_path=database,
        )

        try:
            print("\nPHASE 1: WORKER INITIALIZATION")

            for _ in range(3):
                transport, worker = await start_worker(
                    port=0
                )

                port = transport.get_extra_info(
                    "sockname"
                )[1]

                workers.append((worker, port))
                print("Worker started:", port)

            ports = [
                port for _, port in workers
            ]

            print("\nPHASE 2: AUTOMATIC DISCOVERY")

            discovery = await register_discovered_workers(
                pool,
                ports,
                timeout=0.5,
            )

            assert len(discovery["healthy"]) == 3

            print("Discovery:", discovery)

            print("\nPHASE 3: ROUND ROBIN EXECUTION")

            results = await asyncio.gather(
                *[
                    pool.submit(square, number)
                    for number in range(1, 10)
                ]
            )

            assert results == [
                number * number
                for number in range(1, 10)
            ]

            print("Results:", results)

            print("\nPHASE 4: LEAST LOADED SCHEDULING")

            await pool.set_scheduling_strategy(
                "least_loaded"
            )

            results = await asyncio.gather(
                *[
                    pool.submit(square, number)
                    for number in range(10, 16)
                ]
            )

            assert results == [
                number * number
                for number in range(10, 16)
            ]

            print("Results:", results)

            print("\nPHASE 5: PERSISTENT TASK HISTORY")

            task_id, submission = await pool.submit_tracked(
                square,
                20,
            )

            result = await submission
            await asyncio.sleep(0)

            assert result == 400

            record = pool.get_persisted_task(task_id)

            assert record is not None
            assert record["state"] == "COMPLETED"

            print("Tracked task:", task_id)
            print("Result:", result)
            print("Persisted record:", record)

            print("\nPHASE 6: FAILURE HANDLING")

            failed_id, submission = await pool.submit_tracked(
                failing_task
            )

            try:
                await submission
            except RuntimeError as exc:
                print("Expected error:", exc)
            else:
                raise AssertionError(
                    "Expected task failure"
                )

            await asyncio.sleep(0)

            record = pool.get_persisted_task(failed_id)

            assert record["state"] == "FAILED"

            print("Failed task persisted:", record)

            print("\nPHASE 7: WORKER AVAILABILITY")

            stopped_worker, stopped_port = workers[0]

            await stopped_worker.shutdown(
                cancel_pending=True
            )

            health = await pool.check_workers(
                timeout=0.5
            )

            assert health[stopped_port] is False

            print("Worker health:", health)

            result = await pool.submit(square, 25)

            assert result == 625

            print("Healthy worker result:", result)

            print("\nPHASE 8: PERFORMANCE VERIFICATION")

            report = await run_benchmark(
                pool,
                total_tasks=100,
                concurrency=8,
            )

            assert report["successful"] == 100
            assert report["failed"] == 0

            print(
                json.dumps(
                    report,
                    indent=2,
                )
            )

            print("\nPHASE 9: FINAL STATISTICS")

            print(
                "Worker statistics:",
                pool.get_worker_stats(),
            )

            print(
                "Task history:",
                pool.get_task_history_stats(),
            )

            print(
                "Persistence:",
                pool.get_persistence_status(),
            )

            print("\nAll integrated assertions passed.")

        finally:
            try:
                await pool.close()
            finally:
                for worker, _ in workers:
                    await worker.shutdown(
                        cancel_pending=True
                    )

        print("\nPHASE 10: PERSISTENCE REOPEN")

        reopened = WorkerPool(
            database_path=database
        )

        try:
            completed = reopened.get_persisted_task(
                task_id
            )

            failed = reopened.get_persisted_task(
                failed_id
            )

            assert completed["state"] == "COMPLETED"
            assert failed["state"] == "FAILED"

            print("Completed record restored:", completed)
            print("Failed record restored:", failed)

        finally:
            await reopened.close()

        print("Original pool closed:", pool.closed)
        print("Reopened pool closed:", reopened.closed)

    print("Temporary database cleaned up.")
    print("=" * 65)
    print("FINAL PROJECT DEMONSTRATION COMPLETED")
    print("=" * 65)


if __name__ == "__main__":
    asyncio.run(main())
