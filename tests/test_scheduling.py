"""Tests for configurable and load-aware scheduling."""

import asyncio
import unittest
from unittest.mock import AsyncMock, Mock

from meshweaver.worker_pool import WorkerPool


class SchedulingTests(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.pool = WorkerPool()
        self.addAsyncCleanup(self.pool.close)

    def add_worker(
        self,
        port,
        healthy=True,
        assigned=0,
        successful=0,
        failed=0,
    ):
        client = Mock()
        client.submit = AsyncMock(return_value=port)

        self.pool.workers[port] = {
            "transport": Mock(),
            "client": client,
            "healthy": healthy,
            "assigned": assigned,
            "successful": successful,
            "failed": failed,
        }

        return client

    def clear_pending(self):
        for entry in self.pool.workers.values():
            entry["successful"] = (
                entry["assigned"] - entry["failed"]
            )

    async def test_default_round_robin(self):
        self.assertEqual(
            self.pool.strategy, "round_robin"
        )

        self.add_worker(9001)
        self.add_worker(9002)
        self.add_worker(9003)

        results = [
            await self.pool.submit(abs, -5)
            for _ in range(6)
        ]

        self.assertEqual(
            results,
            [9001, 9002, 9003, 9001, 9002, 9003],
        )

    async def test_least_loaded_initialization(self):
        pool = WorkerPool(strategy="least_loaded")

        self.assertEqual(
            pool.strategy, "least_loaded"
        )

        status = pool.get_scheduling_status()

        self.assertEqual(
            status["strategy"], "least_loaded"
        )

        self.assertEqual(status["total_pending"], 0)
        self.assertIsNone(
            status["minimum_healthy_load"]
        )

        await pool.close()

    async def test_invalid_strategy_validation(self):
        invalid_values = [
            None,
            True,
            123,
            "",
            "random",
            "LEAST_LOADED",
            [],
        ]

        for value in invalid_values:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    WorkerPool(strategy=value)

                with self.assertRaises(ValueError):
                    await self.pool.set_scheduling_strategy(
                        value
                    )

        self.assertEqual(
            self.pool.strategy, "round_robin"
        )

    async def test_runtime_strategy_switching(self):
        changed = await self.pool.set_scheduling_strategy(
            "least_loaded"
        )

        self.assertTrue(changed)

        self.assertEqual(
            self.pool.strategy, "least_loaded"
        )

        changed = await self.pool.set_scheduling_strategy(
            "least_loaded"
        )

        self.assertFalse(changed)

        changed = await self.pool.set_scheduling_strategy(
            "round_robin"
        )

        self.assertTrue(changed)

        await self.pool.close()

        with self.assertRaises(RuntimeError):
            await self.pool.set_scheduling_strategy(
                "least_loaded"
            )

    async def test_minimum_workload_selection(self):
        await self.pool.set_scheduling_strategy(
            "least_loaded"
        )

        self.addCleanup(self.clear_pending)

        self.add_worker(9001, assigned=5)
        self.add_worker(9002, assigned=3)
        self.add_worker(9003, assigned=1)

        result = await self.pool.submit(abs, -10)

        self.assertEqual(result, 9003)

        stats = self.pool.get_worker_stats()

        self.assertEqual(stats[9001]["pending"], 5)
        self.assertEqual(stats[9002]["pending"], 3)
        self.assertEqual(stats[9003]["pending"], 1)

        self.assertEqual(
            stats[9003]["successful"], 1
        )

    async def test_fair_tie_breaking(self):
        await self.pool.set_scheduling_strategy(
            "least_loaded"
        )

        for port in (9001, 9002, 9003):
            self.add_worker(port)

        results = [
            await self.pool.submit(abs, -5)
            for _ in range(6)
        ]

        self.assertEqual(
            results,
            [9001, 9002, 9003, 9001, 9002, 9003],
        )

    async def test_unavailable_worker_exclusion(self):
        await self.pool.set_scheduling_strategy(
            "least_loaded"
        )

        self.addCleanup(self.clear_pending)

        unavailable = self.add_worker(
            9001, healthy=False
        )

        unchecked = self.add_worker(
            9002, healthy=None
        )

        self.add_worker(
            9003, healthy=True, assigned=4
        )

        result = await self.pool.submit(abs, -5)

        self.assertEqual(result, 9003)

        unavailable.submit.assert_not_awaited()
        unchecked.submit.assert_not_awaited()

    async def test_no_eligible_workers(self):
        await self.pool.set_scheduling_strategy(
            "least_loaded"
        )

        with self.assertRaisesRegex(
            RuntimeError, "No workers registered"
        ):
            await self.pool.submit(abs, -5)

        self.add_worker(9001, healthy=False)
        self.add_worker(9002, healthy=None)

        with self.assertRaisesRegex(
            RuntimeError,
            "No healthy workers available",
        ):
            await self.pool.submit(abs, -5)

    async def test_concurrent_workload_distribution(self):
        await self.pool.set_scheduling_strategy(
            "least_loaded"
        )

        release = asyncio.Event()
        all_started = asyncio.Event()
        started = 0

        def make_submit(port):
            async def submit(*args, **kwargs):
                nonlocal started

                started += 1

                if started == 9:
                    all_started.set()

                await release.wait()

                return port

            return submit

        for port in (9001, 9002, 9003):
            client = self.add_worker(port)
            client.submit.side_effect = make_submit(port)

        tasks = [
            asyncio.create_task(
                self.pool.submit(abs, -i)
            )
            for i in range(9)
        ]

        try:
            await asyncio.wait_for(
                all_started.wait(), timeout=2.0
            )

            status = self.pool.get_scheduling_status()

            self.assertEqual(
                status["total_pending"], 9
            )

            self.assertEqual(
                status["worker_loads"],
                {9001: 3, 9002: 3, 9003: 3},
            )

            self.assertEqual(
                status["minimum_healthy_load"], 3
            )

            self.assertEqual(
                status["maximum_healthy_load"], 3
            )

        finally:
            release.set()

            results = await asyncio.gather(
                *tasks, return_exceptions=True
            )

        self.assertEqual(results.count(9001), 3)
        self.assertEqual(results.count(9002), 3)
        self.assertEqual(results.count(9003), 3)

        self.assertEqual(
            self.pool.get_scheduling_status()[
                "total_pending"
            ],
            0,
        )

    async def test_failure_accounting_and_metrics(self):
        await self.pool.set_scheduling_strategy(
            "least_loaded"
        )

        client = self.add_worker(9001)

        client.submit.side_effect = RuntimeError(
            "Simulated task failure"
        )

        with self.assertRaisesRegex(
            RuntimeError, "Simulated task failure"
        ):
            await self.pool.submit(abs, -5)

        stats = self.pool.get_worker_stats()[9001]

        self.assertEqual(stats["assigned"], 1)
        self.assertEqual(stats["successful"], 0)
        self.assertEqual(stats["failed"], 1)
        self.assertEqual(stats["pending"], 0)

        status = self.pool.get_scheduling_status()

        self.assertEqual(status["total_pending"], 0)
        self.assertEqual(status["healthy_workers"], 1)
        self.assertEqual(
            status["worker_loads"], {9001: 0}
        )


if __name__ == "__main__":
    unittest.main()
