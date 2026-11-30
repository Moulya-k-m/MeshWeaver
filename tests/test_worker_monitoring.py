"""Day 20 automated worker health monitoring tests."""

import asyncio
import unittest

from meshweaver.broker import start_worker
from meshweaver.worker_pool import WorkerPool


async def square(number):
    return number * number


async def slow_square(number):
    await asyncio.sleep(0.5)
    return number * number


class WorkerMonitoringTests(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.pool = WorkerPool()
        self.running_workers = []

    async def asyncTearDown(self):
        try:
            await self.pool.stop_monitoring()
            await self.pool.close()
        finally:
            for transport, worker in self.running_workers:
                await worker.shutdown(cancel_pending=True)

            await asyncio.sleep(0)

    async def create_worker(self, port=0, register=True):
        transport, worker = await start_worker(port=port)

        self.running_workers.append((transport, worker))

        actual_port = transport.get_extra_info(
            "sockname"
        )[1]

        if register:
            await self.pool.add_worker(actual_port)

        return actual_port, worker

    async def wait_until(self, condition, timeout=5.0):
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout

        while not condition():
            if loop.time() >= deadline:
                self.fail("Expected condition was not reached")

            await asyncio.sleep(0.02)

    async def start_monitor(self):
        return await self.pool.start_monitoring(
            interval=0.05,
            timeout=0.3,
        )

    async def test_initial_monitoring_status(self):
        status = self.pool.get_monitoring_status()

        self.assertFalse(status["active"])
        self.assertIsNone(status["interval"])
        self.assertIsNone(status["timeout"])
        self.assertEqual(status["cycles"], 0)
        self.assertEqual(status["errors"], 0)
        self.assertEqual(status["registered_workers"], 0)
        self.assertEqual(status["healthy_workers"], 0)
        self.assertEqual(status["unavailable_workers"], 0)
        self.assertEqual(status["recovery_events"], 0)
        self.assertIsNone(status["last_health_check"])

    async def test_start_monitoring(self):
        port, worker = await self.create_worker()

        started = await self.start_monitor()

        self.assertTrue(started)

        await self.wait_until(
            lambda: self.pool.get_worker_stats()[port][
                "healthy"
            ] is True
        )

        status = self.pool.get_monitoring_status()

        self.assertTrue(status["active"])
        self.assertEqual(status["interval"], 0.05)
        self.assertEqual(status["timeout"], 0.3)
        self.assertEqual(status["healthy_workers"], 1)
        self.assertIsNotNone(status["last_health_check"])

    async def test_duplicate_monitoring_prevention(self):
        first = await self.start_monitor()

        original_task = self.pool.monitor_task

        second = await self.pool.start_monitoring(
            interval=0.1,
            timeout=0.5,
        )

        self.assertTrue(first)
        self.assertFalse(second)

        self.assertIs(
            self.pool.monitor_task,
            original_task,
        )

        self.assertEqual(
            self.pool.get_monitoring_status()["interval"],
            0.05,
        )

    async def test_invalid_monitoring_configuration(self):
        invalid_values = [
            0,
            -1,
            True,
            False,
            None,
            "invalid",
            float("inf"),
            float("-inf"),
            float("nan"),
        ]

        for value in invalid_values:
            with self.subTest(interval=value):
                with self.assertRaises(ValueError):
                    await self.pool.start_monitoring(
                        interval=value,
                        timeout=0.3,
                    )

            with self.subTest(timeout=value):
                with self.assertRaises(ValueError):
                    await self.pool.start_monitoring(
                        interval=0.05,
                        timeout=value,
                    )

        self.assertFalse(
            self.pool.get_monitoring_status()["active"]
        )

    async def test_periodic_health_checks(self):
        await self.create_worker()

        await self.start_monitor()

        await self.wait_until(
            lambda: self.pool.get_monitoring_status()[
                "cycles"
            ] >= 3
        )

        status = self.pool.get_monitoring_status()

        self.assertGreaterEqual(status["cycles"], 3)
        self.assertEqual(status["errors"], 0)
        self.assertEqual(status["healthy_workers"], 1)
        self.assertIsNotNone(status["last_health_check"])

    async def test_automatic_unavailable_worker_detection(self):
        port1, worker1 = await self.create_worker()
        port2, worker2 = await self.create_worker()

        await self.start_monitor()

        await self.wait_until(
            lambda: self.pool.get_monitoring_status()[
                "healthy_workers"
            ] == 2
        )

        await worker1.shutdown()

        await self.wait_until(
            lambda: self.pool.get_worker_stats()[port1][
                "healthy"
            ] is False
        )

        status = self.pool.get_monitoring_status()

        self.assertEqual(status["unavailable_workers"], 1)
        self.assertEqual(status["healthy_workers"], 1)
        self.assertEqual(status["unavailable_events"], 1)

        result = await self.pool.submit(
            square, 5, timeout=5.0
        )

        self.assertEqual(result, 25)

        stats = self.pool.get_worker_stats()

        self.assertEqual(stats[port1]["assigned"], 0)
        self.assertEqual(stats[port2]["assigned"], 1)

    async def test_automatic_worker_recovery(self):
        port, worker = await self.create_worker()

        await self.start_monitor()

        await self.wait_until(
            lambda: self.pool.get_worker_stats()[port][
                "healthy"
            ] is True
        )

        await worker.shutdown()

        await self.wait_until(
            lambda: self.pool.get_worker_stats()[port][
                "healthy"
            ] is False
        )

        with self.assertRaisesRegex(
            RuntimeError,
            "No healthy workers available",
        ):
            await self.pool.submit(square, 5)

        await self.create_worker(
            port=port,
            register=False,
        )

        await self.wait_until(
            lambda: self.pool.get_worker_stats()[port][
                "healthy"
            ] is True
        )

        status = self.pool.get_monitoring_status()

        self.assertEqual(status["recovery_events"], 1)
        self.assertEqual(status["healthy_workers"], 1)
        self.assertEqual(status["unavailable_workers"], 0)

        result = await self.pool.submit(
            square, 6, timeout=5.0
        )

        self.assertEqual(result, 36)

    async def test_stop_and_restart_monitoring(self):
        await self.create_worker()
        await self.start_monitor()

        await self.wait_until(
            lambda: self.pool.get_monitoring_status()[
                "cycles"
            ] >= 1
        )

        original_task = self.pool.monitor_task

        stopped = await self.pool.stop_monitoring()

        self.assertTrue(stopped)
        self.assertTrue(original_task.done())
        self.assertFalse(
            self.pool.get_monitoring_status()["active"]
        )

        previous_cycles = (
            self.pool.get_monitoring_status()["cycles"]
        )

        await asyncio.sleep(0.15)

        self.assertEqual(
            self.pool.get_monitoring_status()["cycles"],
            previous_cycles,
        )

        self.assertFalse(
            await self.pool.stop_monitoring()
        )

        self.assertTrue(await self.start_monitor())

        await self.wait_until(
            lambda: self.pool.get_monitoring_status()[
                "cycles"
            ] > previous_cycles
        )

        self.assertIsNot(
            self.pool.monitor_task,
            original_task,
        )

    async def test_monitor_cleanup_on_pool_closure(self):
        await self.create_worker()
        await self.start_monitor()

        await self.wait_until(
            lambda: self.pool.get_monitoring_status()[
                "cycles"
            ] >= 1
        )

        monitor = self.pool.monitor_task

        await self.pool.close()

        self.assertTrue(self.pool.closed)
        self.assertTrue(monitor.done())
        self.assertIsNone(self.pool.monitor_task)

        self.assertFalse(
            self.pool.get_monitoring_status()["active"]
        )

        with self.assertRaisesRegex(
            RuntimeError,
            "Worker pool is closed",
        ):
            await self.pool.start_monitoring()

        await self.pool.close()

    async def test_pending_task_protection_with_monitoring(self):
        port, worker = await self.create_worker()

        await self.start_monitor()

        await self.wait_until(
            lambda: self.pool.get_worker_stats()[port][
                "healthy"
            ] is True
        )

        task = asyncio.create_task(
            self.pool.submit(
                slow_square,
                7,
                timeout=5.0,
            )
        )

        try:
            await self.wait_until(
                lambda: self.pool.get_worker_stats()[port][
                    "pending"
                ] == 1
            )

            with self.assertRaisesRegex(
                RuntimeError,
                "Cannot close pool with pending tasks",
            ):
                await self.pool.close()

            self.assertFalse(self.pool.closed)

            self.assertTrue(
                self.pool.get_monitoring_status()["active"]
            )

        finally:
            result = await task

        self.assertEqual(result, 49)

        await self.pool.close()

        self.assertTrue(self.pool.closed)

        self.assertFalse(
            self.pool.get_monitoring_status()["active"]
        )


if __name__ == "__main__":
    unittest.main()
