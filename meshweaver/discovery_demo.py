"""Live demonstration of automatic worker discovery."""

import asyncio

from meshweaver.broker import start_worker
from meshweaver.worker_pool import WorkerPool
from meshweaver.discovery import register_discovered_workers


async def calculate_square(number):
    await asyncio.sleep(0.05)
    return number * number


async def main():
    pool = WorkerPool(
        strategy="least_loaded"
    )

    workers = []

    print("=" * 60)
    print("MESHWEAVER - AUTOMATIC WORKER DISCOVERY")
    print("=" * 60)

    try:
        print("\nPHASE 1: START WORKERS")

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

        result = await register_discovered_workers(
            pool,
            ports,
        )

        print("Discovered:", result["discovered"])
        print("Registered:", result["registered"])
        print("Healthy:", result["healthy"])

        assert len(result["discovered"]) == 3
        assert len(result["registered"]) == 3
        assert len(result["healthy"]) == 3

        print("\nPHASE 3: DUPLICATE PREVENTION")

        repeated = await register_discovered_workers(
            pool,
            ports,
        )

        assert repeated["registered"] == []

        print("Duplicate registrations prevented.")

        print("\nPHASE 4: DISTRIBUTED EXECUTION")

        results = await asyncio.gather(
            *[
                pool.submit(calculate_square, number)
                for number in range(1, 10)
            ]
        )

        expected = [
            number * number
            for number in range(1, 10)
        ]

        assert results == expected

        print("Task results:", results)

        print("\nPHASE 5: UNAVAILABLE WORKER")

        stopped_worker, stopped_port = workers[0]

        await stopped_worker.shutdown(
            cancel_pending=True
        )

        result = await register_discovered_workers(
            pool,
            ports,
        )

        assert stopped_port not in result["discovered"]
        assert len(result["discovered"]) == 2

        print("Unavailable worker:", stopped_port)
        print("Responsive workers:", result["discovered"])

        print("\nPHASE 6: DISCOVER NEW WORKER")

        transport, worker = await start_worker(
            port=0
        )

        new_port = transport.get_extra_info(
            "sockname"
        )[1]

        workers.append((worker, new_port))

        result = await register_discovered_workers(
            pool,
            ports + [new_port],
        )

        assert new_port in result["registered"]
        assert new_port in result["healthy"]

        print("New worker discovered:", new_port)

        print("\nFINAL WORKER STATISTICS")

        for port, stats in pool.get_worker_stats().items():
            print(port, stats)

        print("\nAll discovery assertions passed.")

    finally:
        try:
            await pool.close()
        finally:
            for worker, _ in workers:
                await worker.shutdown(
                    cancel_pending=True
                )

    print("Pool closed:", pool.closed)
    print("AUTOMATIC DISCOVERY DEMO COMPLETED")


if __name__ == "__main__":
    asyncio.run(main())
