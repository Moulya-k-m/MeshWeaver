"""Day 22 exponential reconnection backoff tests."""

import unittest
from unittest.mock import AsyncMock, Mock, patch

from meshweaver.worker_pool import WorkerPool


class ReconnectionBackoffTests(
    unittest.IsolatedAsyncioTestCase
):

    async def asyncSetUp(self):
        self.pool = WorkerPool()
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
        self.entry["assigned"] = (
            self.entry["successful"]
            + self.entry["failed"]
        )

        await self.pool.close()

    async def test_default_backoff_configuration(self):
        self.assertEqual(
            self.pool.backoff_initial, 0.5
        )
        self.assertEqual(
            self.pool.backoff_max, 8.0
        )

    async def test_custom_backoff_configuration(self):
        pool = WorkerPool(
            backoff_initial=0.2,
            backoff_max=4.0,
        )

        self.assertEqual(pool.backoff_initial, 0.2)
        self.assertEqual(pool.backoff_max, 4.0)

        await pool.close()

    async def test_invalid_backoff_configuration(self):
        invalid = [
            0, -1, True, None, "invalid",
            float("inf"), float("nan"),
        ]

        for value in invalid:
            with self.subTest(initial=value):
                with self.assertRaises(ValueError):
                    WorkerPool(backoff_initial=value)

            with self.subTest(maximum=value):
                with self.assertRaises(ValueError):
                    WorkerPool(backoff_max=value)

        with self.assertRaises(ValueError):
            WorkerPool(
                backoff_initial=10,
                backoff_max=2,
            )

    async def test_initial_backoff_delay(self):
        health = await self.pool.check_workers()

        self.assertFalse(health[self.port])

        status = self.pool.get_reconnection_status()[
            self.port
        ]

        self.assertEqual(status["delay"], 0.5)
        self.assertEqual(status["retry_in"], 0.5)
        self.assertEqual(status["attempts"], 0)

    async def test_exponential_delay_increment(self):
        await self.pool.check_workers()

        with patch(
            "meshweaver.worker_pool.start_client",
            new_callable=AsyncMock,
        ) as reconnect:

            reconnect.return_value = (
                Mock(), self.client
            )

            for expected in [1.0, 2.0, 4.0]:
                self.clock = self.entry[
                    "next_reconnect_at"
                ]

                await self.pool.check_workers()

                self.assertEqual(
                    self.entry["reconnect_delay"],
                    expected,
                )

            self.assertEqual(reconnect.await_count, 3)
            self.assertEqual(
                self.entry["reconnect_attempts"], 3
            )

    async def test_maximum_delay_protection(self):
        await self.pool.check_workers()

        with patch(
            "meshweaver.worker_pool.start_client",
            new_callable=AsyncMock,
        ) as reconnect:

            reconnect.return_value = (
                Mock(), self.client
            )

            for _ in range(10):
                self.clock = self.entry[
                    "next_reconnect_at"
                ]

                await self.pool.check_workers()

            self.assertEqual(
                self.entry["reconnect_delay"], 8.0
            )

    async def test_reconnection_cooldown_enforcement(self):
        await self.pool.check_workers()

        with patch(
            "meshweaver.worker_pool.start_client",
            new_callable=AsyncMock,
        ) as reconnect:

            await self.pool.check_workers()
            await self.pool.check_workers()

            reconnect.assert_not_awaited()

        self.assertEqual(
            self.entry["reconnect_skipped"], 2
        )
        self.assertEqual(
            self.entry["reconnect_attempts"], 0
        )

    async def test_successful_recovery_resets_backoff(self):
        await self.pool.check_workers()

        self.clock = self.entry["next_reconnect_at"]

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

        status = self.pool.get_reconnection_status()[
            self.port
        ]

        self.assertEqual(status["attempts"], 0)
        self.assertEqual(status["delay"], 0.0)
        self.assertEqual(status["retry_in"], 0.0)

        self.assertEqual(
            self.pool.recovery_events, 1
        )

        self.transport.close.assert_called_once()

    async def test_reconnection_failure_handling(self):
        await self.pool.check_workers()

        self.clock = self.entry["next_reconnect_at"]

        with patch(
            "meshweaver.worker_pool.start_client",
            new_callable=AsyncMock,
        ) as reconnect:

            reconnect.side_effect = OSError(
                "Connection failed"
            )

            health = await self.pool.check_workers()

        self.assertFalse(health[self.port])

        self.assertEqual(
            self.entry["reconnect_attempts"], 1
        )

        self.assertEqual(
            self.entry["reconnect_delay"], 1.0
        )

        self.assertIs(
            self.entry["transport"], self.transport
        )

        self.transport.close.assert_not_called()

    async def test_pending_task_protection(self):
        await self.pool.check_workers()

        self.entry["assigned"] = 1
        self.clock = self.entry["next_reconnect_at"]

        with patch(
            "meshweaver.worker_pool.start_client",
            new_callable=AsyncMock,
        ) as reconnect:

            await self.pool.check_workers()

            reconnect.assert_not_awaited()

        self.assertEqual(
            self.entry["reconnect_attempts"], 0
        )

        self.transport.close.assert_not_called()


if __name__ == "__main__":
    unittest.main()
