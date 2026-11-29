
"""MeshWeaver task broker and metrics demonstration."""

import asyncio

from meshweaver.broker import start_client, start_worker
from meshweaver.logging_config import setup_logging


def square(number):
    return number * number


def divide(a, b):
    return a / b


async def slow_square(number):
    await asyncio.sleep(0.3)
    return number * number


async def main():
    print("\n========== MeshWeaver Demo ==========\n")

    worker_transport, worker = await start_worker(port=0)

    port = worker_transport.get_extra_info("sockname")[1]

    client_transport, client = await start_client(port=port)

    try:
        print("1. Checking worker health...\n")

        healthy = await client.check_health(timeout=1.0)

        print(
            "Worker health:",
            "HEALTHY" if healthy else "UNAVAILABLE",
        )

        print("\n2. Testing concurrent tasks...\n")

        results = await asyncio.gather(
            *(client.submit(square, n) for n in (5, 10, 25))
        )

        print("\nConcurrent task results:", results)

        print("\n3. Testing remote error handling...\n")

        try:
            await client.submit(divide, 10, 0)

        except RuntimeError as exc:
            print("\nExpected remote error:", exc)

        print("\n4. Task Execution Metrics")
        print("--------------------------------")

        metrics = client.get_metrics()

        print("Total submitted:", metrics["submitted"])
        print("Successful tasks:", metrics["successful"])
        print("Failed tasks:", metrics["failed"])
        print("Pending tasks:", metrics["pending"])
        print("Retries:", metrics["retries"])
        print("Timeouts:", metrics["timeouts"])

        print(
            "Average completion time:",
            metrics["average_duration"],
            "seconds",
        )

        print(
            "Success rate:",
            f'{metrics["success_rate"]:.2f}%',
        )


        print("\n5. Duplicate Task Prevention")

        result = await client.submit(
            slow_square,
            7,
            timeout=0.1,
            retries=10,
        )

        print("Task result:", result)
        print("Duplicate packets handled:", worker.duplicate_count)
        print("Retry count:", client.get_metrics()["retries"])
        print("Active tasks:", len(worker.in_flight))

        print("\n6. Remote Task Cancellation")

        submission = asyncio.create_task(
            client.submit(
                slow_square, 12,
                timeout=2.0,
                retries=0,
            )
        )

        for _ in range(100):
            active_ids = client.get_active_task_ids()

            if active_ids:
                break

            await asyncio.sleep(0.001)

        if not active_ids:
            await submission
            raise RuntimeError("No active task found")

        task_id = active_ids[0]

        print("Remote cancellation requested:", task_id)

        cancelled = await client.cancel_task(
            task_id,
            timeout=1.0,
            retries=2,
        )

        print("Cancellation ACK received:", cancelled)

        try:
            await submission
        except RuntimeError as exc:
            print("Expected cancellation:", exc)

        print("Cancellation successful:", cancelled)
        print("Cancelled tasks:", worker.cancelled_count)
        print("Active tasks:", len(worker.in_flight))

        print("\n7. Remote Task Status Query")

        status = await client.query_task_status(
            task_id
        )

        print("Remote task status:")

        if status is not None:
            for key, value in status.items():
                print(f"{key}: {value}")

        unknown = await client.query_task_status(
            "unknown-task"
        )

        print("Unknown task status:", unknown)
        print(
            "Pending status queries:",
            len(client.status_pending),
        )

        print("\n8. Graceful Worker Shutdown")

        await worker.shutdown()

        print("Worker shutting down:", worker.shutting_down)
        print("Remaining tasks:", len(worker.tasks))


        print("\n9. Task Lifecycle Summary")

        record = worker.get_task_status(task_id)

        for key, value in record.items():
            print(f"{key}: {value}")

        print("\nWorker task state counts:")

        for state, count in worker.get_task_state_counts().items():
            print(f"{state}: {count}")

        print("\n10. Dedicated Cancellation Metrics")

        metrics = client.get_metrics()

        for key, value in metrics.items():
            print(f"{key}: {value}")


        print("\n11. Shutdown Timeout Management")

        timeout_worker_transport, timeout_worker = (
            await start_worker(port=0)
        )

        timeout_port = (
            timeout_worker_transport
            .get_extra_info("sockname")[1]
        )

        timeout_client_transport, timeout_client = (
            await start_client(port=timeout_port)
        )

        submission = None

        try:
            submission = asyncio.create_task(
                timeout_client.submit(
                    slow_square,
                    10,
                    timeout=3.0,
                    retries=0,
                )
            )

            for _ in range(200):
                if timeout_worker.running > 0:
                    break
                await asyncio.sleep(0.005)
            else:
                raise RuntimeError("Task did not start")

            print("Running tasks:", timeout_worker.running)
            print("Shutdown grace period: 0.05 seconds")

            await timeout_worker.shutdown(timeout=0.05)

            try:
                await submission
            except RuntimeError as exc:
                print("Expected cancellation:", exc)

            print("\nShutdown status:")

            for key, value in (
                timeout_worker.get_shutdown_status().items()
            ):
                print(f"{key}: {value}")

            print(
                "Cancelled tasks:",
                timeout_worker.cancelled_count,
            )

            print(
                "Remaining queued tasks:",
                len(timeout_worker.waiting),
            )

        finally:
            await timeout_worker.shutdown(
                cancel_pending=True
            )

            if submission is not None:
                await asyncio.gather(
                    submission,
                    return_exceptions=True,
                )

            timeout_client_transport.close()
            timeout_worker_transport.close()

        print("\n========== Demo Completed ==========\n")

    finally:
        client_transport.close()
        worker_transport.close()


if __name__ == "__main__":
    setup_logging()
    asyncio.run(main())
