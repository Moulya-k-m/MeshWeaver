"""Automated tests for localhost worker discovery."""

import asyncio
import unittest

from meshweaver.broker import start_worker
from meshweaver.worker_pool import WorkerPool

from meshweaver.discovery import (
    validate_ports,
    discover_workers,
    register_discovered_workers,
)


class DiscoveryValidationTests(unittest.TestCase):

    def test_valid_ports(self):
        self.assertEqual(
            validate_ports([9001, 9002]),
            [9001, 9002],
        )

    def test_duplicate_ports(self):
        self.assertEqual(
            validate_ports([9001, 9001, 9002]),
            [9001, 9002],
        )

    def test_invalid_ports(self):
        for port in [
            0, -1, 65536, True,
            "9001", None, 1.5,
        ]:
            with self.subTest(port=port):
                with self.assertRaises(ValueError):
                    validate_ports([port])

    def test_candidate_limit(self):
        with self.assertRaises(ValueError):
            validate_ports(range(1, 258))


class WorkerDiscoveryTests(
    unittest.IsolatedAsyncioTestCase
):

    async def asyncSetUp(self):
        self.pool = WorkerPool()
        self.workers = []

    async def start_test_worker(self):
        transport, worker = await start_worker(
            port=0
        )

        port = transport.get_extra_info(
            "sockname"
        )[1]

        self.workers.append(worker)

        return worker, port

    async def asyncTearDown(self):
        try:
            await self.pool.close()
        finally:
            for worker in self.workers:
                await worker.shutdown(
                    cancel_pending=True
                )

    async def test_empty_discovery(self):
        self.assertEqual(
            await discover_workers([]),
            [],
        )

    async def test_invalid_timeout(self):
        for timeout in [
            0, -1, True,
            float("inf"), float("nan"),
        ]:
            with self.subTest(timeout=timeout):
                with self.assertRaises(ValueError):
                    await discover_workers(
                        [],
                        timeout=timeout,
                    )

    async def test_invalid_concurrency(self):
        for value in [0, -1, True, 65, 1.5]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    await discover_workers(
                        [],
                        concurrency=value,
                    )

    async def test_live_worker_discovery(self):
        _, first = await self.start_test_worker()
        _, second = await self.start_test_worker()

        result = await discover_workers(
            [first, second, first],
            timeout=0.5,
        )

        self.assertEqual(
            result,
            [first, second],
        )

    async def test_unavailable_worker(self):
        worker, port = await self.start_test_worker()

        await worker.shutdown(
            cancel_pending=True
        )

        await asyncio.sleep(0.05)

        result = await discover_workers(
            [port],
            timeout=0.2,
        )

        self.assertEqual(result, [])

    async def test_automatic_registration(self):
        _, port = await self.start_test_worker()

        result = await register_discovered_workers(
            self.pool,
            [port],
            timeout=0.5,
        )

        self.assertEqual(
            result["registered"],
            [port],
        )

        self.assertEqual(
            result["healthy"],
            [port],
        )

        repeated = await register_discovered_workers(
            self.pool,
            [port],
            timeout=0.5,
        )

        self.assertEqual(
            repeated["registered"],
            [],
        )

        self.assertEqual(
            len(self.pool.workers),
            1,
        )


if __name__ == "__main__":
    unittest.main()
