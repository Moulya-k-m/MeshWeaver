"""Day 18 tests for graceful shutdown timeout management."""

import asyncio
import time
import unittest

from unittest.mock import Mock

from meshweaver.broker import Worker, decode
from tests.test_deduplication import create_packet, ADDRESS


async def fast_task(number):
    await asyncio.sleep(0.02)
    return number * number


async def slow_task(number):
    await asyncio.sleep(1.0)
    return number * number


def sync_task(number):
    time.sleep(0.3)
    return number * number


class ShutdownTimeoutTests(
    unittest.IsolatedAsyncioTestCase
):

    async def asyncSetUp(self):
        self.worker = Worker(
            max_concurrent=1,
            max_queue=5,
        )

        self.transport = Mock()
        self.worker.connection_made(self.transport)

    async def asyncTearDown(self):
        await self.worker.shutdown(
            cancel_pending=True
        )

    def send_task(
        self, task_id, function=slow_task
    ):
        packet = create_packet(
            task_id, function, 5
        )

        self.worker.datagram_received(
            packet, ADDRESS
        )

    async def wait_until(self, condition):
        for _ in range(200):
            if condition():
                return

            await asyncio.sleep(0.005)

        self.fail("Condition not reached")

    def assert_shutdown_clean(self):
        status = self.worker.get_shutdown_status()

        self.assertTrue(status["completed"])
        self.assertTrue(status["shutting_down"])
        self.assertEqual(status["remaining_tasks"], 0)
        self.assertEqual(status["running_sync_tasks"], 0)

        self.assertEqual(len(self.worker.waiting), 0)
        self.assertEqual(len(self.worker.in_flight), 0)
        self.assertEqual(len(self.worker.task_map), 0)
        self.assertEqual(self.worker.running, 0)

        self.transport.close.assert_called_once()

    async def test_initial_shutdown_status(self):
        status = self.worker.get_shutdown_status()

        self.assertFalse(status["shutting_down"])
        self.assertFalse(status["completed"])
        self.assertFalse(status["timed_out"])
        self.assertEqual(status["remaining_tasks"], 0)

    async def test_shutdown_without_tasks(self):
        await self.worker.shutdown(timeout=0.1)

        self.assert_shutdown_clean()

        self.assertFalse(
            self.worker.get_shutdown_status()["timed_out"]
        )

    async def test_completion_within_timeout(self):
        self.send_task("fast", fast_task)

        await self.worker.shutdown(timeout=1.0)

        result = decode(
            self.worker.completed["fast"]
        )

        self.assertTrue(result["ok"])
        self.assertEqual(result["value"], 25)

        self.assertFalse(
            self.worker.get_shutdown_status()["timed_out"]
        )

        self.assert_shutdown_clean()

    async def test_running_async_timeout(self):
        self.send_task("running")

        await self.wait_until(
            lambda: self.worker.running == 1
        )

        await self.worker.shutdown(timeout=0.05)

        self.assertTrue(
            self.worker.get_shutdown_status()["timed_out"]
        )

        record = self.worker.get_task_status("running")

        self.assertEqual(
            record["state"], "CANCELLED"
        )

        self.assert_shutdown_clean()

    async def test_queued_task_timeout(self):
        self.send_task("running")
        self.send_task("queued")

        await self.wait_until(
            lambda: "queued" in self.worker.waiting
            and self.worker.running == 1
        )

        await self.worker.shutdown(timeout=0.05)

        for task_id in ("running", "queued"):
            record = self.worker.get_task_status(task_id)

            self.assertEqual(
                record["state"], "CANCELLED"
            )

        self.assertEqual(
            self.worker.cancelled_count, 2
        )

        self.assert_shutdown_clean()

    async def test_synchronous_task_protection(self):
        self.send_task("sync", sync_task)

        await self.wait_until(
            lambda: "sync" in self.worker.sync_running
        )

        await self.worker.shutdown(timeout=0.01)

        status = self.worker.get_shutdown_status()

        self.assertTrue(status["timed_out"])

        result = decode(
            self.worker.completed["sync"]
        )

        self.assertTrue(result["ok"])
        self.assertEqual(result["value"], 25)

        self.assertEqual(
            self.worker.get_task_status("sync")["state"],
            "COMPLETED",
        )

        self.assertEqual(
            self.worker.cancelled_count, 0
        )

        self.assert_shutdown_clean()

    async def test_invalid_shutdown_timeout(self):
        invalid_values = (
            0, -1, True, False,
            "invalid", float("inf"),
            float("-inf"), float("nan"),
        )

        for value in invalid_values:
            with self.subTest(timeout=value):
                with self.assertRaises(ValueError):
                    await self.worker.shutdown(
                        timeout=value
                    )

        self.assertFalse(self.worker.shutting_down)
        self.transport.close.assert_not_called()

    async def test_repeated_shutdown(self):
        await self.worker.shutdown(timeout=0.1)

        await self.worker.shutdown(timeout=0.2)

        await self.worker.shutdown(
            cancel_pending=True
        )

        self.assert_shutdown_clean()

    async def test_concurrent_shutdown(self):
        self.send_task("fast", fast_task)

        await asyncio.gather(
            self.worker.shutdown(timeout=1.0),
            self.worker.shutdown(timeout=1.0),
            self.worker.shutdown(timeout=1.0),
        )

        self.assert_shutdown_clean()

        self.assertEqual(
            self.worker.get_task_status("fast")["state"],
            "COMPLETED",
        )

    async def test_shutdown_caller_cancellation(self):
        self.send_task("slow")

        caller = asyncio.create_task(
            self.worker.shutdown(timeout=0.05)
        )

        await self.wait_until(
            lambda: self.worker.shutting_down
        )

        caller.cancel()

        with self.assertRaises(asyncio.CancelledError):
            await caller

        await self.worker.shutdown()

        self.assertTrue(
            self.worker.get_shutdown_status()["timed_out"]
        )

        self.assert_shutdown_clean()


if __name__ == "__main__":
    unittest.main()
