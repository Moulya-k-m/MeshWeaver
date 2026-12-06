"""Day 25 pool-level task status routing demonstration."""

import asyncio

from meshweaver.broker import Worker
from meshweaver.worker_pool import WorkerPool


async def slow_square(number, delay=3.0):

    await asyncio.sleep(delay)

    return number * number


async def failing_task():

    await asyncio.sleep(0.1)

    raise ValueError("Intentional failure")


def square(number):

    return number * number


async def wait_for_status(
    pool, task_id, expected, timeout=5.0
):

    loop = asyncio.get_running_loop()

    deadline = loop.time() + timeout

    while loop.time() < deadline:

        status = await pool.query_task_status(
            task_id,
            timeout=0.5,
            retries=0,
        )

        if status and status["state"] == expected:

            return status

        await asyncio.sleep(0.02)

    raise TimeoutError(
        f"Task did not reach {expected}"
    )


async def main():

    print("=" * 65)
    print("MESHWEAVER - DAY 25")
    print("POOL-LEVEL TASK STATUS ROUTING")
    print("=" * 65)

    pool = WorkerPool(
        strategy="round_robin"
    )

    workers = {}
    submissions = []

    async def submit(function, *args):

        task_id, submission = (
            await pool.submit_tracked(
                function,
                *args,
                timeout=15.0,
                retries=0,
            )
        )

        submissions.append(submission)

        return task_id, submission

    try:

        print("\nPHASE 1: Worker registration")

        loop = asyncio.get_running_loop()

        for _ in range(2):

            transport, worker = (
                await loop.create_datagram_endpoint(
                    lambda: Worker(
                        max_concurrent=1,
                        max_queue=5,
                    ),
                    local_addr=("127.0.0.1", 0),
                )
            )

            port = transport.get_extra_info(
                "sockname"
            )[1]

            workers[port] = worker

            await pool.add_worker(port)

        health = await pool.check_workers()

        print("Registered workers:", list(workers))
        print("Initial health:", health)

        assert all(health.values())

        print("\nPHASE 2: Running task status")

        first_id, first = await submit(
            slow_square, 5, 6.0
        )

        second_id, second = await submit(
            slow_square, 6, 6.0
        )

        first_port = pool.get_task_worker(first_id)

        second_port = pool.get_task_worker(second_id)

        assert first_port != second_port

        first_status = await wait_for_status(
            pool, first_id, "RUNNING"
        )

        second_status = await wait_for_status(
            pool, second_id, "RUNNING"
        )

        print("First worker:", first_port)
        print("First task state:", first_status["state"])

        print("Second worker:", second_port)
        print("Second task state:", second_status["state"])

        assert first_status["started_at"] is not None

        print("\nPHASE 3: Queued task status")

        queued_id, queued = await submit(
            slow_square, 7, 0.2
        )

        queued_port = pool.get_task_worker(
            queued_id
        )

        assert queued_port == first_port

        queued_status = await wait_for_status(
            pool, queued_id, "QUEUED"
        )

        print("Queued worker:", queued_port)

        print(
            "Queued task state:",
            queued_status["state"],
        )

        print(
            "Queued task started_at:",
            queued_status["started_at"],
        )

        assert queued_status["started_at"] is None

        print("\nPHASE 4: Cancelled task status")

        accepted = await pool.cancel_task(
            second_id
        )

        print("Cancellation accepted:", accepted)

        assert accepted is True

        try:

            await second

        except RuntimeError as exc:

            print("Cancellation response:", str(exc))

            assert "Task cancelled" in str(exc)

        else:

            raise AssertionError(
                "Cancellation did not stop task"
            )

        cancelled_status = await wait_for_status(
            pool, second_id, "CANCELLED"
        )

        print(
            "Cancelled task state:",
            cancelled_status["state"],
        )

        assert (
            cancelled_status["completed_at"]
            is not None
        )

        print("\nPHASE 5: Failed task status")

        failed_id, failed = await submit(
            failing_task
        )

        try:

            await failed

        except RuntimeError as exc:

            print("Expected failure:", str(exc))

        else:

            raise AssertionError(
                "Failing task unexpectedly succeeded"
            )

        failed_status = await wait_for_status(
            pool, failed_id, "FAILED"
        )

        print(
            "Failed task state:",
            failed_status["state"],
        )

        print(
            "Failure details:",
            failed_status["error"],
        )

        assert "ValueError" in failed_status["error"]

        print("\nPHASE 6: Completed task status")

        first_result = await first

        queued_result = await queued

        assert first_result == 25
        assert queued_result == 49

        completed_status = await wait_for_status(
            pool, first_id, "COMPLETED"
        )

        queued_completed = await wait_for_status(
            pool, queued_id, "COMPLETED"
        )

        print("First task result:", first_result)

        print(
            "First task final state:",
            completed_status["state"],
        )

        print("Queued task result:", queued_result)

        print(
            "Queued task final state:",
            queued_completed["state"],
        )

        assert (
            completed_status["completed_at"]
            is not None
        )

        print("\nPHASE 7: Unknown and invalid queries")

        unknown = await pool.query_task_status(
            "unknown-task"
        )

        print("Unknown task status:", unknown)

        assert unknown is None

        try:

            await pool.query_task_status("")

        except ValueError as exc:

            print("Invalid task ID rejected:", str(exc))

        else:

            raise AssertionError(
                "Invalid task ID was accepted"
            )

        print("\nPHASE 8: Post-query execution")

        results = await asyncio.gather(
            *[
                pool.submit(square, number)
                for number in range(8, 12)
            ]
        )

        print("New task results:", results)

        assert results == [64, 81, 100, 121]

        print("\nPHASE 9: Final statistics")

        await asyncio.sleep(0)

        stats = pool.get_worker_stats()

        for port, entry in stats.items():

            print(port, entry)

            assert entry["pending"] == 0

        assigned = sum(
            entry["assigned"]
            for entry in stats.values()
        )

        successful = sum(
            entry["successful"]
            for entry in stats.values()
        )

        failed_count = sum(
            entry["failed"]
            for entry in stats.values()
        )

        print("Total assigned tasks:", assigned)
        print("Successful tasks:", successful)
        print("Unsuccessful tasks:", failed_count)

        print("Intentional cancellations:", 1)
        print("Intentional execution failures:", 1)

        print(
            "Remaining active tracked tasks:",
            pool.get_active_task_ids(),
        )

        assert assigned == 8
        assert successful == 6
        assert failed_count == 2

        assert pool.get_active_task_ids() == []

        print("\nVerified remote states:")
        print("QUEUED")
        print("RUNNING")
        print("COMPLETED")
        print("FAILED")
        print("CANCELLED")

        print("\nAll demonstration assertions passed.")

    finally:

        print("\nPHASE 10: Graceful shutdown")

        for worker in workers.values():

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

    print("\nDAY 25 DEMONSTRATION COMPLETED")
    print("=" * 65)


if __name__ == "__main__":

    asyncio.run(main())
