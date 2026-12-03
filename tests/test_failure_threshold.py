"""Day 23 consecutive worker failure threshold tests."""

import unittest
from unittest.mock import AsyncMock, Mock, patch

from meshweaver.worker_pool import WorkerPool


class FailureThresholdTests(
    unittest.IsolatedAsyncioTestCase
):

    async def asyncSetUp(self):
        self.pool = WorkerPool(failure_threshold=3)
        self.port = 9998
        self.clock = 100.0

        self.transport = Mock()
        self.client = Mock()

        self.client.check_health = AsyncMock(
            return_value=False
        )

        self.entry = {
            "transport": self.transport,
            "client": self.client,
            "healthy": True,
            "assigned": 0,
            "successful": 0,
            "failed": 0,
            "reconnect_attempts": 0,
            "reconnect_delay": 0.0,
            "next_reconnect_at": 0.0,
            "reconnect_skipped": 0,
            "consecutive_failures": 0,
            "total_health_failures": 0,
        }

        self.pool.workers[self.port] = self.entry

        clock_patch = patch.object(
            self.pool,
            "_now",
            side_effect=lambda: self.clock,
        )

        clock_patch.start()
        self.addCleanup(clock_patch.stop)

    async def asyncTearDown(self):
        await self.pool.close()

    async def test_default_failure_threshold(self):
        pool = WorkerPool()

        self.assertEqual(
            pool.failure_threshold, 1
        )

        await pool.close()

    async def test_custom_failure_threshold(self):
        pool = WorkerPool(failure_threshold=5)

        self.assertEqual(
            pool.failure_threshold, 5
        )

        await pool.close()

    async def test_invalid_failure_threshold(self):
        invalid_values = [
            0, -1, True, False,
            None, 1.5, "3", [], {},
        ]

        for value in invalid_values:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    WorkerPool(
                        failure_threshold=value
                    )

    async def test_single_failure_tolerance(self):
        health = await self.pool.check_workers()

        self.assertTrue(health[self.port])

        status = self.pool.get_failure_status()[
            self.port
        ]

        self.assertEqual(
            status["consecutive_failures"], 1
        )

        self.assertTrue(status["suspect"])

        self.assertEqual(
            self.pool.unavailable_events, 0
        )

        self.assertEqual(
            self.entry["reconnect_delay"], 0.0
        )

        port, _ = self.pool._select_worker()
        self.assertEqual(port, self.port)

    async def test_failure_threshold_enforcement(self):
        for expected in [1, 2]:
            health = await self.pool.check_workers()

            self.assertTrue(health[self.port])

            self.assertEqual(
                self.entry["consecutive_failures"],
                expected,
            )

        health = await self.pool.check_workers()

        self.assertFalse(health[self.port])

        self.assertEqual(
            self.entry["consecutive_failures"], 3
        )

        self.assertEqual(
            self.pool.unavailable_events, 1
        )

        self.assertEqual(
            self.entry["reconnect_delay"], 0.5
        )

        with self.assertRaises(RuntimeError):
            self.pool._select_worker()

    async def test_successful_heartbeat_resets_counter(self):
        await self.pool.check_workers()
        await self.pool.check_workers()

        self.assertEqual(
            self.entry["consecutive_failures"], 2
        )

        self.client.check_health.return_value = True

        health = await self.pool.check_workers()

        self.assertTrue(health[self.port])

        self.assertEqual(
            self.entry["consecutive_failures"], 0
        )

        self.assertEqual(
            self.entry["total_health_failures"], 2
        )

        self.client.check_health.return_value = False

        health = await self.pool.check_workers()

        self.assertTrue(health[self.port])

        self.assertEqual(
            self.entry["consecutive_failures"], 1
        )

    async def test_unchecked_worker_protection(self):
        self.entry["healthy"] = None

        health = await self.pool.check_workers()

        self.assertIsNone(health[self.port])

        with self.assertRaises(RuntimeError):
            self.pool._select_worker()

        await self.pool.check_workers()

        self.assertIsNone(self.entry["healthy"])

        health = await self.pool.check_workers()

        self.assertFalse(health[self.port])

        self.assertEqual(
            self.pool.unavailable_events, 1
        )

    async def test_cooldown_skip_protection(self):
        for _ in range(3):
            await self.pool.check_workers()

        with patch(
            "meshweaver.worker_pool.start_client",
            new_callable=AsyncMock,
        ) as reconnect:

            await self.pool.check_workers()
            await self.pool.check_workers()

            reconnect.assert_not_awaited()

        self.assertEqual(
            self.entry["consecutive_failures"], 3
        )

        self.assertEqual(
            self.entry["total_health_failures"], 3
        )

        self.assertEqual(
            self.entry["reconnect_skipped"], 2
        )

        self.assertEqual(
            self.pool.unavailable_events, 1
        )

    async def test_recovery_resets_failure_counter(self):
        for _ in range(3):
            await self.pool.check_workers()

        self.clock = self.entry[
            "next_reconnect_at"
        ]

        recovered_client = Mock()

        recovered_client.check_health = AsyncMock(
            return_value=True
        )

        with patch(
            "meshweaver.worker_pool.start_client",
            new_callable=AsyncMock,
        ) as reconnect:

            reconnect.return_value = (
                Mock(), recovered_client
            )

            health = await self.pool.check_workers()

        self.assertTrue(health[self.port])

        self.assertEqual(
            self.entry["consecutive_failures"], 0
        )

        self.assertEqual(
            self.entry["total_health_failures"], 3
        )

        self.assertEqual(
            self.entry["reconnect_delay"], 0.0
        )

        self.assertEqual(
            self.pool.recovery_events, 1
        )

        self.assertFalse(
            self.pool.get_failure_status()[
                self.port
            ]["suspect"]
        )

    async def test_monitoring_failure_statistics(self):
        await self.pool.check_workers()

        status = self.pool.get_monitoring_status()

        self.assertEqual(
            status["failure_threshold"], 3
        )

        self.assertEqual(
            status["suspect_workers"], 1
        )

        self.assertEqual(
            status["total_health_failures"], 1
        )

        self.assertEqual(
            status["healthy_workers"], 1
        )

        await self.pool.check_workers()
        await self.pool.check_workers()

        status = self.pool.get_monitoring_status()

        self.assertEqual(
            status["suspect_workers"], 0
        )

        self.assertEqual(
            status["unavailable_workers"], 1
        )

        self.assertEqual(
            status["total_health_failures"], 3
        )


if __name__ == "__main__":
    unittest.main()
