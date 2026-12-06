"""Day 24 pool-level task cancellation demonstration."""

import asyncio

from meshweaver.broker import start_worker
from meshweaver.worker_pool import WorkerPool


async def slow_square(number, delay=3.0):
    await asyncio.sleep(delay)
    return number * number


def square(number):
    return number * number


async def wait_for_running(worker, task_id):

    loop = asyncio.get_running_loop()
    deadline = loop.time() + 2.0

    while loop.time() < deadline:

        status = worker.get_task_status(task_id)

        if status and status["state"] == "RUNNING":
            return

        await asyncio.sleep(0.01)

    raise TimeoutError("Task did not reach RUNNING state")


async def main():

    print("=" * 65)
    print("MESHWEAVER - DAY 24")
    print("POOL-LEVEL TASK CANCELLATION")
    print("=" * 65)

    pool = WorkerPool(strategy="round_robin")

    workers = {}
    submissions = []

    try:

        print("\nPHASE 1: Worker registration")

        for _ in range(2):

            transport, worker = await start_worker(port=0)

            port = transport.get_extra_info(
                "sockname"
            )[1]

            workers[port] = worker

            await pool.add_worker(port)

        health = await pool.check_workers()

        print("Registered workers:", list(workers))
        print("Initial health:", health)

        assert all(health.values())

        print("\nPHASE 2: Tracked task submission")

        first_id, first = await pool.submit_tracked(
            slow_square,
            5,
            timeout=8.0,
            retries=0,
        )

        submissions.append(first)

        second_id, second = await pool.submit_tracked(
            slow_square,
            6,
            timeout=8.0,
            retries=0,
        )

        submissions.append(second)

        first_port = pool.get_task_worker(first_id)
        second_port = pool.get_task_worker(second_id)

        print("First task ID:", first_id)
        print("First worker:", first_port)

        print("Second task ID:", second_id)
        print("Second worker:", second_port)

        print("Active tasks:", pool.get_active_task_ids())

        assert first_id != second_id
        assert first_port != second_port

        await asyncio.gather(
            wait_for_running(
                workers[first_port], first_id
            ),
            wait_for_running(
                workers[second_port], second_id
            ),
        )

        print("Both tasks are running.")

        print("\nPHASE 3: Pool-level cancellation")

        cancelled = await pool.cancel_task(second_id)

        print("Cancellation accepted:", cancelled)

        assert cancelled is True

        try:

            await second

        except RuntimeError as exc:

            print("Cancelled task response:", str(exc))

            assert "Task cancelled" in str(exc)

        else:

            raise AssertionError(
                "Cancelled task unexpectedly succeeded"
            )

        status = workers[second_port].get_task_status(
            second_id
        )

        print("Cancelled task state:", status["state"])

        assert status["state"] == "CANCELLED"

        print("\nPHASE 4: Unaffected worker execution")

        first_result = await first

        print("Unaffected task result:", first_result)

        assert first_result == 25

        status = workers[first_port].get_task_status(
            first_id
        )

        print("Unaffected task state:", status["state"])

        assert status["state"] == "COMPLETED"

        print("\nPHASE 5: Invalid and completed task protection")

        unknown = await pool.cancel_task(
            "unknown-task"
        )

        completed = await pool.cancel_task(first_id)

        print("Unknown task cancellation:", unknown)
        print("Completed task cancellation:", completed)

        assert unknown is False
        assert completed is False

        try:

            await pool.cancel_task("")

        except ValueError as exc:

            print("Invalid task ID rejected:", str(exc))

        else:

            raise AssertionError(
                "Invalid task ID was accepted"
            )

        print("\nPHASE 6: Post-cancellation execution")

        results = await asyncio.gather(
            *[
                pool.submit(square, number)
                for number in range(7, 11)
            ]
        )

        print("New task results:", results)

        assert results == [49, 64, 81, 100]

        print("\nPHASE 7: Final statistics")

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

        failed = sum(
            entry["failed"]
            for entry in stats.values()
        )

        print("Total assigned tasks:", assigned)
        print("Successful tasks:", successful)
        print("Unsuccessful tasks:", failed)
        print("Intentional cancellations:", 1)

        print(
            "Remaining active tracked tasks:",
            pool.get_active_task_ids(),
        )

        assert assigned == 6
        assert successful == 5
        assert failed == 1

        assert pool.get_active_task_ids() == []

        print("\nAll demonstration assertions passed.")

    finally:

        print("\nPHASE 8: Graceful shutdown")

        for worker in workers.values():

            await worker.shutdown(
                cancel_pending=True
            )

        if submissions:

            await asyncio.gather(
                *submissions,
                return_exceptions=True,
            )

        await asyncio.sleep(0)

        await pool.close()

        print("Pool closed:", pool.closed)
        print("Worker shutdown completed.")

    print("\nDAY 24 DEMONSTRATION COMPLETED")
    print("=" * 65)


if __name__ == "__main__":

    asyncio.run(main())
