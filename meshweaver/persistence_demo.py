"""Day 27 - Persistent task history demonstration."""

import asyncio

from pathlib import Path
from tempfile import TemporaryDirectory

from meshweaver.broker import Worker
from meshweaver.worker_pool import WorkerPool


def square(number):
    return number * number


async def slow_square(number):
    await asyncio.sleep(10)
    return number * number


async def failing_task():
    raise ValueError("Intentional demonstration failure")


async def wait_for_running(pool, task_id):

    loop = asyncio.get_running_loop()

    deadline = loop.time() + 5

    while loop.time() < deadline:

        status = await pool.query_task_status(
            task_id,
            timeout=0.5,
            retries=0,
        )

        if (
            status is not None
            and status["state"] == "RUNNING"
        ):
            return status

        await asyncio.sleep(0.02)

    raise TimeoutError(
        "Task did not reach RUNNING"
    )


async def main():

    print("=" * 65)
    print("MESHWEAVER - DAY 27")
    print("PERSISTENT TASK HISTORY USING SQLITE")
    print("=" * 65)

    with TemporaryDirectory() as directory:

        database = (
            Path(directory)
            / "meshweaver-history.db"
        )

        pool = WorkerPool(
            history_limit=2,
            database_path=database,
        )

        workers = []
        submissions = []
        completed_ids = []

        async def submit(function, *args):

            task_id, submission = (
                await pool.submit_tracked(
                    function,
                    *args,
                    timeout=15,
                    retries=0,
                )
            )

            submissions.append(submission)

            return task_id, submission

        try:

            print("\nPHASE 1: Database initialization")

            print(
                "Database created:",
                database.exists(),
            )

            print(
                "Persistence enabled:",
                pool.get_persistence_status()[
                    "enabled"
                ],
            )

            print(
                "Initial statistics:",
                pool.get_persistence_status()[
                    "statistics"
                ],
            )

            assert database.exists()

            print("\nPHASE 2: Worker registration")

            loop = asyncio.get_running_loop()

            ports = []

            for _ in range(2):

                transport, worker = (
                    await loop.create_datagram_endpoint(
                        lambda: Worker(
                            max_concurrent=2,
                            max_queue=10,
                        ),
                        local_addr=(
                            "127.0.0.1",
                            0,
                        ),
                    )
                )

                workers.append(worker)

                port = transport.get_extra_info(
                    "sockname"
                )[1]

                ports.append(port)

                await pool.add_worker(port)

            health = await pool.check_workers()

            print("Registered workers:", ports)
            print("Worker health:", health)

            assert len(health) == 2
            assert all(health.values())

            print("\nPHASE 3: Successful task persistence")

            for number in [2, 3, 4, 5]:

                task_id, submission = await submit(
                    square,
                    number,
                )

                completed_ids.append(task_id)

                result = await submission

                await asyncio.sleep(0)

                record = pool.get_persisted_task(
                    task_id
                )

                print(
                    f"Task {number} -> {result}",
                    "| State:",
                    record["state"],
                    "| Worker:",
                    record["worker_port"],
                )

                assert result == number * number

                assert (
                    record["state"] == "COMPLETED"
                )

                assert record["completed_at"] is not None

            print("\nPHASE 4: Failed task persistence")

            failed_id, failed = await submit(
                failing_task
            )

            try:

                await failed

            except RuntimeError as error:

                print("Expected failure:", error)

            else:

                raise AssertionError(
                    "Expected task failure"
                )

            await asyncio.sleep(0)

            failed_record = pool.get_persisted_task(
                failed_id
            )

            print(
                "Persisted failure state:",
                failed_record["state"],
            )

            print(
                "Persisted error:",
                failed_record["error"],
            )

            assert failed_record["state"] == "FAILED"

            print("\nPHASE 5: Cancellation persistence")

            cancelled_id, cancelled = await submit(
                slow_square,
                6,
            )

            initial_record = pool.get_persisted_task(
                cancelled_id
            )

            print(
                "Initial persisted state:",
                initial_record["state"],
            )

            assert (
                initial_record["state"] == "SUBMITTED"
            )

            status = await wait_for_running(
                pool,
                cancelled_id,
            )

            print(
                "Remote task state:",
                status["state"],
            )

            accepted = await pool.cancel_task(
                cancelled_id
            )

            print("Cancellation accepted:", accepted)

            assert accepted

            try:

                await cancelled

            except RuntimeError as error:

                print("Cancellation response:", error)

                assert str(error) == "Task cancelled"

            else:

                raise AssertionError(
                    "Expected task cancellation"
                )

            await asyncio.sleep(0)

            cancelled_record = (
                pool.get_persisted_task(
                    cancelled_id
                )
            )

            print(
                "Persisted cancellation state:",
                cancelled_record["state"],
            )

            assert (
                cancelled_record["state"] == "CANCELLED"
            )

            print("\nPHASE 6: Bounded memory vs SQLite")

            history = pool.get_task_history_stats()

            persistence = pool.get_persistence_status()

            print("Memory history:", history)

            print(
                "Persistent history:",
                persistence["statistics"],
            )

            assert history["finished_routes"] == 2

            assert history["active_routes"] == 0

            assert history["evicted_routes"] == 4

            assert (
                persistence["statistics"]["total"] == 6
            )

            oldest_id = completed_ids[0]

            print(
                "Oldest in-memory route:",
                pool.get_task_worker(oldest_id),
            )

            print(
                "Oldest persistent record:",
                pool.get_persisted_task(oldest_id),
            )

            assert (
                pool.get_task_worker(oldest_id) is None
            )

            assert (
                pool.get_persisted_task(
                    oldest_id
                )["state"] == "COMPLETED"
            )

            print("\nPHASE 7: History filtering")

            completed = pool.list_persisted_tasks(
                state="COMPLETED"
            )

            failed_records = pool.list_persisted_tasks(
                state="FAILED"
            )

            cancelled_records = (
                pool.list_persisted_tasks(
                    state="CANCELLED"
                )
            )

            print(
                "Completed records:",
                len(completed),
            )

            print(
                "Failed records:",
                len(failed_records),
            )

            print(
                "Cancelled records:",
                len(cancelled_records),
            )

            assert len(completed) == 4
            assert len(failed_records) == 1
            assert len(cancelled_records) == 1

            print("\nPHASE 8: Final execution statistics")

            expected = {
                "SUBMITTED": 0,
                "COMPLETED": 4,
                "FAILED": 1,
                "CANCELLED": 1,
                "total": 6,
            }

            print(
                "Persistent statistics:",
                persistence["statistics"],
            )

            print(
                "Storage errors:",
                persistence["storage_errors"],
            )

            assert (
                persistence["statistics"] == expected
            )

            assert persistence["storage_errors"] == 0

            stats = pool.get_worker_stats()

            for port, worker_stats in stats.items():

                print(port, worker_stats)

            assigned = sum(
                item["assigned"]
                for item in stats.values()
            )

            successful = sum(
                item["successful"]
                for item in stats.values()
            )

            unsuccessful = sum(
                item["failed"]
                for item in stats.values()
            )

            pending = sum(
                item["pending"]
                for item in stats.values()
            )

            print("Total assigned:", assigned)
            print("Successful:", successful)
            print("Unsuccessful:", unsuccessful)
            print("Pending:", pending)

            assert assigned == 6
            assert successful == 4
            assert unsuccessful == 2
            assert pending == 0

            print("\nPHASE 9: Close original worker pool")

            await pool.close()

            print("Original pool closed:", pool.closed)

            assert pool.closed

            print("\nPHASE 10: Reopen persistent history")

            reopened_pool = WorkerPool(
                database_path=database
            )

            try:

                restored = (
                    reopened_pool.get_persistence_status()
                )

                print(
                    "Restored statistics:",
                    restored["statistics"],
                )

                records = (
                    reopened_pool.list_persisted_tasks()
                )

                print(
                    "Restored records:",
                    len(records),
                )

                assert (
                    restored["statistics"] == expected
                )

                assert len(records) == 6

                for record in records:

                    print(
                        record["task_id"],
                        "|",
                        record["state"],
                        "| Worker:",
                        record["worker_port"],
                    )

                print(
                    "Restored live routes:",
                    reopened_pool.get_active_task_ids(),
                )

                assert (
                    reopened_pool.get_active_task_ids()
                    == []
                )

                assert (
                    reopened_pool.get_task_worker(
                        oldest_id
                    ) is None
                )

                print(
                    "Historical metadata restored successfully."
                )

                print(
                    "No automatic task replay performed."
                )

            finally:

                await reopened_pool.close()

            print("\nAll demonstration assertions passed.")

        finally:

            print("\nPHASE 11: Resource cleanup")

            for worker in workers:

                await worker.shutdown(
                    cancel_pending=True
                )

            await asyncio.gather(
                *submissions,
                return_exceptions=True,
            )

            await asyncio.sleep(0)

            await pool.close()

            print("Pool closed:", pool.closed)

            print("Worker shutdown completed.")

    print(
        "Temporary database removed:",
        not database.exists(),
    )

    print("\nDAY 27 DEMONSTRATION COMPLETED")
    print("=" * 65)


if __name__ == "__main__":

    asyncio.run(main())
