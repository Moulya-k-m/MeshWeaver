"""Day 26 - Worker pool reliability demonstration."""

import asyncio

from meshweaver.broker import start_worker
from meshweaver.worker_pool import WorkerPool


def square(number):

    return number * number


async def slow_square(number, delay=15.0):

    await asyncio.sleep(delay)

    return number * number


async def wait_for_state(
    pool,
    task_id,
    expected,
    timeout=5.0,
):

    loop = asyncio.get_running_loop()

    deadline = loop.time() + timeout

    while loop.time() < deadline:

        status = await pool.query_task_status(
            task_id,
            timeout=0.5,
            retries=0,
        )

        if (
            status
            and status["state"] == expected
        ):

            return status

        await asyncio.sleep(0.02)

    raise TimeoutError(
        f"Task did not reach {expected}"
    )


async def main():

    pool = WorkerPool(
        history_limit=2,
        backoff_initial=0.2,
        backoff_max=0.8,
    )

    workers = {}
    submissions = []

    async def submit(function, *args):

        task_id, submission = (
            await pool.submit_tracked(
                function,
                *args,
                timeout=20.0,
                retries=0,
            )
        )

        submissions.append(submission)

        return task_id, submission

    print("=" * 65)
    print("MESHWEAVER - DAY 26")
    print("WORKER POOL RELIABILITY")
    print("=" * 65)

    try:

        print("\nPHASE 1: Worker registration")

        for _ in range(2):

            transport, worker = (
                await start_worker(port=0)
            )

            port = transport.get_extra_info(
                "sockname"
            )[1]

            workers[port] = worker

            await pool.add_worker(port)

        ports = list(workers)

        health = await pool.check_workers()

        print("Registered workers:", ports)
        print("Initial health:", health)
        print("History capacity:", pool.history_limit)

        assert all(health.values())

        print("\nPHASE 2: Active task registration")

        active_id, active = await submit(
            slow_square,
            5,
            15.0,
        )

        status = await wait_for_state(
            pool,
            active_id,
            "RUNNING",
        )

        active_port = pool.get_task_worker(
            active_id
        )

        print("Active task ID:", active_id)
        print("Assigned worker:", active_port)
        print("Active task state:", status["state"])

        print("\nPHASE 3: Bounded history verification")

        completed_ids = []

        for number in (2, 3, 4, 5):

            task_id, submission = await submit(
                square,
                number,
            )

            result = await submission

            await asyncio.sleep(0)

            completed_ids.append(task_id)

            print(
                f"Completed task: {number} -> {result}"
            )

            assert result == number * number

        stats = pool.get_task_history_stats()

        print("History statistics:", stats)

        assert stats["active_routes"] == 1
        assert stats["finished_routes"] == 2
        assert stats["total_routes"] == 3
        assert stats["evicted_routes"] == 2

        print("History capacity verified.")

        print("\nPHASE 4: Active route protection")

        assert active_id in pool.get_active_task_ids()

        print(
            "Active task preserved:",
            active_id in pool.task_routes,
        )

        print("\nPHASE 5: Evicted task handling")

        evicted_id = completed_ids[0]

        evicted_status = (
            await pool.query_task_status(
                evicted_id
            )
        )

        evicted_cancel = await pool.cancel_task(
            evicted_id
        )

        evicted_worker = pool.get_task_worker(
            evicted_id
        )

        print("Evicted task status:", evicted_status)
        print("Evicted task cancellation:", evicted_cancel)
        print("Evicted task worker:", evicted_worker)

        assert evicted_status is None
        assert evicted_cancel is False
        assert evicted_worker is None

        print("\nPHASE 6: Concurrent status queries")

        statuses = await asyncio.gather(
            pool.query_task_status(active_id),
            pool.query_task_status(completed_ids[-1]),
        )

        print(
            "Active task status:",
            statuses[0]["state"],
        )

        print(
            "Retained task status:",
            statuses[1]["state"],
        )

        assert statuses[0]["state"] == "RUNNING"
        assert statuses[1]["state"] == "COMPLETED"

        print("\nPHASE 7: Remote cancellation")

        cancelled = await pool.cancel_task(
            active_id
        )

        print("Cancellation accepted:", cancelled)

        assert cancelled is True

        try:

            await active

        except RuntimeError as error:

            print("Cancellation response:", error)

            assert str(error) == "Task cancelled"

        else:

            raise AssertionError(
                "Expected task cancellation"
            )

        await asyncio.sleep(0)

        status = await pool.query_task_status(
            active_id
        )

        print(
            "Cancelled task state:",
            status["state"],
        )

        assert status["state"] == "CANCELLED"

        stats = pool.get_task_history_stats()

        print("Updated history statistics:", stats)

        assert stats["active_routes"] == 0
        assert stats["finished_routes"] == 2
        assert stats["evicted_routes"] == 3
        assert stats["control_operations"] == 0

        print("\nPHASE 8: Worker recovery")

        recovery_port = active_port

        await workers[recovery_port].shutdown(
            cancel_pending=True
        )

        del workers[recovery_port]

        health = await pool.check_workers(
            timeout=0.3
        )

        print("Health after worker shutdown:", health)

        assert health[recovery_port] is False

        result = await pool.submit(square, 6)

        print("Healthy worker result:", result)

        assert result == 36

        transport, worker = await start_worker(
            port=recovery_port
        )

        workers[recovery_port] = worker

        loop = asyncio.get_running_loop()

        deadline = loop.time() + 5.0

        while loop.time() < deadline:

            health = await pool.check_workers(
                timeout=0.3
            )

            if health[recovery_port] is True:

                break

            await asyncio.sleep(0.1)

        print("Health after recovery:", health)

        assert all(health.values())

        print("\nPHASE 9: Original connection protection")

        try:

            await pool.query_task_status(active_id)

        except RuntimeError as error:

            print("Expected connection protection:", error)

            assert str(error) == (
                "Original task connection unavailable"
            )

        else:

            raise AssertionError(
                "Expected original connection protection"
            )

        print("\nPHASE 10: Post-recovery execution")

        results = await asyncio.gather(
            *[
                pool.submit(square, number)
                for number in (7, 8, 9, 10)
            ]
        )

        print("New task results:", results)

        assert results == [49, 64, 81, 100]

        print("\nPHASE 11: Final statistics")

        worker_stats = pool.get_worker_stats()

        for port, stats in worker_stats.items():

            print(port, stats)

        total = sum(
            entry["assigned"]
            for entry in worker_stats.values()
        )

        successful = sum(
            entry["successful"]
            for entry in worker_stats.values()
        )

        failed = sum(
            entry["failed"]
            for entry in worker_stats.values()
        )

        pending = sum(
            entry["pending"]
            for entry in worker_stats.values()
        )

        history = pool.get_task_history_stats()

        print("Total assigned tasks:", total)
        print("Successful tasks:", successful)
        print("Unsuccessful tasks:", failed)
        print("Pending tasks:", pending)
        print("Final history statistics:", history)

        assert total == 10
        assert successful == 9
        assert failed == 1
        assert pending == 0

        assert history["active_routes"] == 0
        assert history["finished_routes"] == 2
        assert history["evicted_routes"] == 3
        assert history["control_operations"] == 0

        print("\nAll demonstration assertions passed.")

    finally:

        print("\nPHASE 12: Graceful shutdown")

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

    print("\nDAY 26 DEMONSTRATION COMPLETED")
    print("=" * 65)


if __name__ == "__main__":

    asyncio.run(main())
