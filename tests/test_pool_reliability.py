"""Day 26 worker pool reliability tests."""

import asyncio
import unittest

from unittest.mock import AsyncMock, Mock, patch

from meshweaver.broker import start_worker
from meshweaver.worker_pool import WorkerPool


def square(number):

    return number * number


async def slow_square(number, delay=3.0):

    await asyncio.sleep(delay)

    return number * number


class PoolReliabilityTests(
    unittest.IsolatedAsyncioTestCase
):

    async def asyncSetUp(self):

        self.pool = WorkerPool(
            history_limit=2
        )

        self.gate = asyncio.Event()
        self.submissions = []

        for port in (9001, 9002):

            client = Mock()

            client._submit_with_id = AsyncMock(
                side_effect=self.execute_task
            )

            client.query_task_status = AsyncMock(
                return_value={
                    "state": "COMPLETED"
                }
            )

            client.cancel_task = AsyncMock(
                return_value=True
            )

            client.check_health = AsyncMock(
                return_value=False
            )

            self.pool.workers[port] = {
                "transport": Mock(),
                "client": client,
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

    async def execute_task(
        self,
        task_id,
        function,
        args,
        kwargs,
        timeout,
        retries,
    ):

        if args and args[0] == -1:

            await self.gate.wait()

        return function(*args, **kwargs)

    async def asyncTearDown(self):

        self.gate.set()

        await asyncio.gather(
            *self.submissions,
            return_exceptions=True,
        )

        await asyncio.sleep(0)

        await self.pool.close()

    async def submit_task(self, number):

        task_id, submission = (
            await self.pool.submit_tracked(
                square,
                number,
            )
        )

        self.submissions.append(submission)

        return task_id, submission

    async def finish_task(self, number):

        task_id, submission = (
            await self.submit_task(number)
        )

        result = await submission

        await asyncio.sleep(0)

        self.assertEqual(
            result,
            number * number,
        )

        return task_id

    async def test_default_history_capacity(self):

        pool = WorkerPool()

        self.assertEqual(
            pool.history_limit, 256
        )

        self.assertEqual(
            pool.get_task_history_stats()[
                "total_routes"
            ],
            0,
        )

        await pool.close()

    async def test_custom_history_capacity(self):

        pool = WorkerPool(
            history_limit=10
        )

        self.assertEqual(
            pool.history_limit, 10
        )

        await pool.close()

    async def test_invalid_history_capacity(self):

        for value in (
            0,
            -1,
            True,
            False,
            None,
            1.5,
            "256",
            [],
            {},
        ):

            with self.subTest(value=value):

                with self.assertRaises(ValueError):

                    WorkerPool(
                        history_limit=value
                    )

    async def test_completed_route_cleanup(self):

        task_id = await self.finish_task(5)

        route = self.pool.task_routes[
            task_id
        ]

        self.assertFalse(
            route["active"]
        )

        self.assertNotIn(
            "submission", route
        )

        stats = self.pool.get_task_history_stats()

        self.assertEqual(
            stats["finished_routes"], 1
        )

        self.assertEqual(
            stats["active_routes"], 0
        )

    async def test_oldest_finished_route_eviction(self):

        first = await self.finish_task(1)

        second = await self.finish_task(2)

        third = await self.finish_task(3)

        self.assertNotIn(
            first, self.pool.task_routes
        )

        self.assertIn(
            second, self.pool.task_routes
        )

        self.assertIn(
            third, self.pool.task_routes
        )

        stats = self.pool.get_task_history_stats()

        self.assertEqual(
            stats["finished_routes"], 2
        )

        self.assertEqual(
            stats["evicted_routes"], 1
        )

    async def test_active_route_protection(self):

        active_id, active = (
            await self.submit_task(-1)
        )

        for number in range(1, 6):

            await self.finish_task(number)

        self.assertIn(
            active_id,
            self.pool.task_routes,
        )

        self.assertIn(
            active_id,
            self.pool.get_active_task_ids(),
        )

        stats = self.pool.get_task_history_stats()

        self.assertEqual(
            stats["active_routes"], 1
        )

        self.assertEqual(
            stats["finished_routes"], 2
        )

        self.assertEqual(
            stats["total_routes"], 3
        )

        self.gate.set()

        self.assertEqual(
            await active, 1
        )

        await asyncio.sleep(0)

        self.assertIn(
            active_id,
            self.pool.finished_routes,
        )

        self.assertEqual(
            len(self.pool.finished_routes), 2
        )

    async def test_evicted_task_handling(self):

        first = await self.finish_task(1)

        await self.finish_task(2)

        await self.finish_task(3)

        self.assertIsNone(
            self.pool.get_task_worker(first)
        )

        self.assertIsNone(
            await self.pool.query_task_status(
                first
            )
        )

        self.assertFalse(
            await self.pool.cancel_task(first)
        )

    async def test_concurrent_status_and_cancellation(self):

        task_id, _ = await self.submit_task(-1)

        port = self.pool.get_task_worker(
            task_id
        )

        entry = self.pool.workers[port]

        query_started = asyncio.Event()
        cancel_started = asyncio.Event()
        release = asyncio.Event()

        async def query(*args, **kwargs):

            query_started.set()

            await release.wait()

            return {"state": "RUNNING"}

        async def cancel(*args, **kwargs):

            cancel_started.set()

            await release.wait()

            return True

        entry["client"].query_task_status.side_effect = query

        entry["client"].cancel_task.side_effect = cancel

        query_operation = asyncio.create_task(
            self.pool.query_task_status(task_id)
        )

        cancel_operation = asyncio.create_task(
            self.pool.cancel_task(task_id)
        )

        try:

            await asyncio.wait_for(
                asyncio.gather(
                    query_started.wait(),
                    cancel_started.wait(),
                ),
                timeout=2.0,
            )

            self.assertEqual(
                entry["control_operations"], 2
            )

            self.assertFalse(
                self.pool.lock.locked()
            )

            result = await asyncio.wait_for(
                self.finish_task(7),
                timeout=2.0,
            )

            self.assertIsNotNone(result)

        finally:

            release.set()

            results = await asyncio.gather(
                query_operation,
                cancel_operation,
                return_exceptions=True,
            )

        self.assertEqual(
            results[0]["state"], "RUNNING"
        )

        self.assertTrue(results[1])

        self.assertEqual(
            entry["control_operations"], 0
        )

    async def test_connection_protection_during_recovery(self):

        task_id = await self.finish_task(5)

        port = self.pool.get_task_worker(
            task_id
        )

        entry = self.pool.workers[port]

        original_client = entry["client"]
        original_transport = entry["transport"]

        entry["healthy"] = False

        started = asyncio.Event()
        release = asyncio.Event()

        async def query(*args, **kwargs):

            started.set()

            await release.wait()

            return {"state": "COMPLETED"}

        original_client.query_task_status.side_effect = query

        operation = asyncio.create_task(
            self.pool.query_task_status(task_id)
        )

        recovered_client = Mock()

        recovered_client.check_health = AsyncMock(
            return_value=True
        )

        try:

            await asyncio.wait_for(
                started.wait(),
                timeout=2.0,
            )

            with patch(
                "meshweaver.worker_pool.start_client",
                new_callable=AsyncMock,
            ) as reconnect:

                reconnect.return_value = (
                    Mock(),
                    recovered_client,
                )

                await self.pool.check_workers()

                reconnect.assert_not_awaited()

                original_transport.close.assert_not_called()

                with self.assertRaisesRegex(
                    RuntimeError,
                    "pending control operations",
                ):

                    await self.pool.close()

                release.set()

                status = await operation

                self.assertEqual(
                    status["state"], "COMPLETED"
                )

                self.assertEqual(
                    entry["control_operations"], 0
                )

                entry["next_reconnect_at"] = 0.0

                health = await self.pool.check_workers()

                self.assertTrue(health[port])

                self.assertIs(
                    entry["client"],
                    recovered_client,
                )

                original_transport.close.assert_called_once()

                with self.assertRaisesRegex(
                    RuntimeError,
                    "Original task connection unavailable",
                ):

                    await self.pool.query_task_status(
                        task_id
                    )

        finally:

            release.set()

            await asyncio.gather(
                operation,
                return_exceptions=True,
            )


class PoolReliabilityIntegrationTests(
    unittest.IsolatedAsyncioTestCase
):

    async def test_multi_worker_reliability(self):

        pool = WorkerPool(
            history_limit=2
        )

        workers = []
        submissions = []

        async def submit(function, *args):

            task_id, submission = (
                await pool.submit_tracked(
                    function,
                    *args,
                    timeout=10.0,
                    retries=0,
                )
            )

            submissions.append(submission)

            return task_id, submission

        async def wait_running(task_id):

            loop = asyncio.get_running_loop()

            deadline = loop.time() + 3.0

            while loop.time() < deadline:

                status = await pool.query_task_status(
                    task_id,
                    timeout=0.5,
                    retries=0,
                )

                if (
                    status
                    and status["state"] == "RUNNING"
                ):

                    return

                await asyncio.sleep(0.02)

            raise TimeoutError(
                "Task did not reach RUNNING"
            )

        try:

            for _ in range(2):

                transport, worker = (
                    await start_worker(port=0)
                )

                workers.append(worker)

                port = transport.get_extra_info(
                    "sockname"
                )[1]

                await pool.add_worker(port)

            health = await pool.check_workers()

            self.assertTrue(
                all(health.values())
            )

            active_id, active = await submit(
                slow_square, 5, 6.0
            )

            await wait_running(active_id)

            completed_ids = []

            for number in (2, 3, 4):

                task_id, submission = await submit(
                    square, number
                )

                self.assertEqual(
                    await submission,
                    number * number,
                )

                await asyncio.sleep(0)

                completed_ids.append(task_id)

            self.assertIsNone(
                await pool.query_task_status(
                    completed_ids[0]
                )
            )

            self.assertIn(
                active_id,
                pool.get_active_task_ids(),
            )

            status = await pool.query_task_status(
                completed_ids[-1]
            )

            self.assertEqual(
                status["state"], "COMPLETED"
            )

            self.assertTrue(
                await pool.cancel_task(active_id)
            )

            with self.assertRaisesRegex(
                RuntimeError,
                "Task cancelled",
            ):

                await active

            await asyncio.sleep(0)

            status = await pool.query_task_status(
                active_id
            )

            self.assertEqual(
                status["state"], "CANCELLED"
            )

            stats = pool.get_task_history_stats()

            self.assertEqual(
                stats["active_routes"], 0
            )

            self.assertEqual(
                stats["finished_routes"], 2
            )

            self.assertEqual(
                stats["evicted_routes"], 2
            )

            self.assertEqual(
                stats["control_operations"], 0
            )

            results = await asyncio.gather(
                pool.submit(square, 8),
                pool.submit(square, 9),
            )

            self.assertEqual(
                results, [64, 81]
            )

        finally:

            for worker in workers:

                await worker.shutdown(
                    cancel_pending=True
                )

            await asyncio.gather(
                *submissions,
                return_exceptions=True,
            )

            await asyncio.sleep(0)

            await pool.close()


if __name__ == "__main__":

    unittest.main()
