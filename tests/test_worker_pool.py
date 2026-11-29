"""Day 19 tests for multi-worker task distribution."""

import asyncio
import unittest

from meshweaver.broker import start_worker
from meshweaver.worker_pool import WorkerPool


def square(number):
    return number * number


async def slow_square(number):
    await asyncio.sleep(0.2)
    return number * number


class WorkerPoolTests(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.pool = WorkerPool()
        self.running_workers = []

    async def asyncTearDown(self):
        await self.pool.close()

        for transport, worker in self.running_workers:
            await worker.shutdown(cancel_pending=True)

        await asyncio.sleep(0)

    async def create_worker(self):
        transport, worker = await start_worker(port=0)

        self.running_workers.append(
            (transport, worker)
        )

        port = transport.get_extra_info("sockname")[1]

        return port

    async def register_workers(self, count=2):
        ports = []

        for _ in range(count):
            port = await self.create_worker()
            await self.pool.add_worker(port)
            ports.append(port)

        health = await self.pool.check_workers()

        self.assertTrue(all(health.values()))

        return ports

    async def test_worker_registration(self):
        port = await self.create_worker()

        result = await self.pool.add_worker(port)

        self.assertTrue(result)
        self.assertIn(port, self.pool.workers)

        stats = self.pool.get_worker_stats()

        self.assertIsNone(stats[port]["healthy"])
        self.assertEqual(stats[port]["assigned"], 0)

    async def test_duplicate_worker_registration(self):
        port = await self.create_worker()

        first = await self.pool.add_worker(port)
        second = await self.pool.add_worker(port)

        self.assertTrue(first)
        self.assertFalse(second)
        self.assertEqual(len(self.pool.workers), 1)

    async def test_invalid_worker_port(self):
        invalid_ports = (
            0, -1, 65536, True,
            "9998", None, 10.5,
        )

        for port in invalid_ports:
            with self.subTest(port=port):
                with self.assertRaises(ValueError):
                    await self.pool.add_worker(port)

        self.assertEqual(len(self.pool.workers), 0)

    async def test_worker_health_checks(self):
        ports = await self.register_workers(3)

        health = await self.pool.check_workers()

        self.assertEqual(
            health,
            {port: True for port in ports},
        )

    async def test_round_robin_distribution(self):
        ports = await self.register_workers(3)

        results = []

        for number in range(1, 7):
            result = await self.pool.submit(
                square, number
            )
            results.append(result)

        self.assertEqual(
            results, [1, 4, 9, 16, 25, 36]
        )

        stats = self.pool.get_worker_stats()

        for port in ports:
            self.assertEqual(
                stats[port]["assigned"], 2
            )
            self.assertEqual(
                stats[port]["successful"], 2
            )
            self.assertEqual(
                stats[port]["pending"], 0
            )

        for _, worker in self.running_workers:
            self.assertEqual(len(worker.completed), 2)

    async def test_unavailable_worker_exclusion(self):
        ports = await self.register_workers(2)

        _, stopped_worker = self.running_workers[0]

        await stopped_worker.shutdown()
        await asyncio.sleep(0.05)

        health = await self.pool.check_workers(
            timeout=0.2
        )

        self.assertFalse(health[ports[0]])
        self.assertTrue(health[ports[1]])

        result = await self.pool.submit(square, 5)

        self.assertEqual(result, 25)

        stats = self.pool.get_worker_stats()

        self.assertEqual(
            stats[ports[0]]["assigned"], 0
        )

        self.assertEqual(
            stats[ports[1]]["assigned"], 1
        )

    async def test_no_registered_workers(self):
        with self.assertRaisesRegex(
            RuntimeError, "No workers registered"
        ):
            await self.pool.submit(square, 5)

    async def test_no_healthy_workers(self):
        ports = await self.register_workers(1)

        _, worker = self.running_workers[0]

        await worker.shutdown()
        await asyncio.sleep(0.05)

        health = await self.pool.check_workers(
            timeout=0.2
        )

        self.assertFalse(health[ports[0]])

        with self.assertRaisesRegex(
            RuntimeError, "No healthy workers available"
        ):
            await self.pool.submit(square, 5)

    async def test_concurrent_task_distribution(self):
        ports = await self.register_workers(3)

        results = await asyncio.gather(
            *(
                self.pool.submit(
                    slow_square, number,
                    timeout=5.0,
                )
                for number in range(1, 10)
            )
        )

        self.assertEqual(
            results,
            [1, 4, 9, 16, 25, 36, 49, 64, 81],
        )

        stats = self.pool.get_worker_stats()

        for port in ports:
            self.assertEqual(
                stats[port]["assigned"], 3
            )
            self.assertEqual(
                stats[port]["successful"], 3
            )
            self.assertEqual(
                stats[port]["failed"], 0
            )
            self.assertEqual(
                stats[port]["pending"], 0
            )

        for _, worker in self.running_workers:
            self.assertEqual(len(worker.completed), 3)

    async def test_worker_pool_closure(self):
        ports = await self.register_workers(1)

        submission = asyncio.create_task(
            self.pool.submit(slow_square, 5)
        )

        try:
            for _ in range(200):
                stats = self.pool.get_worker_stats()

                if stats[ports[0]]["pending"] == 1:
                    break

                await asyncio.sleep(0.005)
            else:
                self.fail("Pending task not detected")

            with self.assertRaisesRegex(
                RuntimeError,
                "Cannot close pool with pending tasks",
            ):
                await self.pool.close()

        finally:
            result = await submission

        self.assertEqual(result, 25)

        await self.pool.close()
        await self.pool.close()

        self.assertTrue(self.pool.closed)

        with self.assertRaisesRegex(
            RuntimeError, "Worker pool is closed"
        ):
            await self.pool.submit(square, 5)

        with self.assertRaisesRegex(
            RuntimeError, "Worker pool is closed"
        ):
            await self.pool.add_worker(ports[0])

        with self.assertRaisesRegex(
            RuntimeError, "Worker pool is closed"
        ):
            await self.pool.check_workers()


if __name__ == "__main__":
    unittest.main()
