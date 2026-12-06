"""Day 25 pool-level task status routing tests."""

import asyncio
import unittest

from unittest.mock import AsyncMock, Mock

from meshweaver.worker_pool import WorkerPool


def square(number):
    return number * number


class PoolStatusTests(
    unittest.IsolatedAsyncioTestCase
):

    async def asyncSetUp(self):

        self.pool = WorkerPool()
        self.gate = asyncio.Event()
        self.submissions = []

        for port in (9001, 9002):

            client = Mock()

            client._submit_with_id = AsyncMock(
                side_effect=self.execute_task
            )

            client.query_task_status = AsyncMock(
                return_value=None
            )

            self.pool.workers[port] = {
                "transport": Mock(),
                "client": client,
                "healthy": True,
                "assigned": 0,
                "successful": 0,
                "failed": 0,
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

    async def submit_task(self):

        task_id, submission = (
            await self.pool.submit_tracked(
                square, 5
            )
        )

        self.submissions.append(submission)

        return task_id, submission

    def get_client(self, task_id):

        port = self.pool.get_task_worker(
            task_id
        )

        return self.pool.workers[port]["client"]

    async def test_correct_status_routing(self):

        first_id, _ = await self.submit_task()

        second_id, _ = await self.submit_task()

        first_client = self.get_client(first_id)
        second_client = self.get_client(second_id)

        second_client.query_task_status.return_value = {
            "state": "RUNNING"
        }

        status = await self.pool.query_task_status(
            second_id
        )

        self.assertEqual(
            status["state"], "RUNNING"
        )

        first_client.query_task_status.assert_not_awaited()

        second_client.query_task_status.assert_awaited_once_with(
            second_id,
            timeout=1.0,
            retries=2,
        )

    async def test_running_status(self):

        task_id, _ = await self.submit_task()

        client = self.get_client(task_id)

        client.query_task_status.return_value = {
            "state": "RUNNING"
        }

        status = await self.pool.query_task_status(
            task_id
        )

        self.assertEqual(
            status["state"], "RUNNING"
        )

    async def test_completed_status(self):

        task_id, submission = await self.submit_task()

        self.gate.set()

        self.assertEqual(await submission, 25)

        await asyncio.sleep(0)

        client = self.get_client(task_id)

        client.query_task_status.return_value = {
            "state": "COMPLETED"
        }

        status = await self.pool.query_task_status(
            task_id
        )

        self.assertEqual(
            status["state"], "COMPLETED"
        )

        self.assertNotIn(
            task_id,
            self.pool.get_active_task_ids(),
        )

    async def test_failed_status(self):

        task_id, _ = await self.submit_task()

        client = self.get_client(task_id)

        client.query_task_status.return_value = {
            "state": "FAILED",
            "error": "ValueError: Intentional failure",
        }

        status = await self.pool.query_task_status(
            task_id
        )

        self.assertEqual(
            status["state"], "FAILED"
        )

        self.assertIn(
            "ValueError", status["error"]
        )

    async def test_cancelled_status(self):

        task_id, _ = await self.submit_task()

        client = self.get_client(task_id)

        client.query_task_status.return_value = {
            "state": "CANCELLED"
        }

        status = await self.pool.query_task_status(
            task_id
        )

        self.assertEqual(
            status["state"], "CANCELLED"
        )

    async def test_unknown_task_status(self):

        status = await self.pool.query_task_status(
            "unknown-task"
        )

        self.assertIsNone(status)

        for entry in self.pool.workers.values():

            entry["client"].query_task_status.assert_not_awaited()

    async def test_invalid_query_parameters(self):

        invalid_ids = [
            "",
            None,
            123,
            [],
            "x" * 65,
        ]

        for task_id in invalid_ids:

            with self.subTest(task_id=task_id):

                with self.assertRaises(ValueError):

                    await self.pool.query_task_status(
                        task_id
                    )

        for timeout in (0, -1, True, float("inf")):

            with self.assertRaises(ValueError):

                await self.pool.query_task_status(
                    "unknown",
                    timeout=timeout,
                )

        for retries in (-1, True, 1.5, None):

            with self.assertRaises(ValueError):

                await self.pool.query_task_status(
                    "unknown",
                    retries=retries,
                )

    async def test_original_client_protection(self):

        task_id, _ = await self.submit_task()

        port = self.pool.get_task_worker(task_id)

        replacement = Mock()

        replacement.query_task_status = AsyncMock()

        self.pool.workers[port]["client"] = replacement

        with self.assertRaisesRegex(
            RuntimeError,
            "Original task connection unavailable",
        ):

            await self.pool.query_task_status(
                task_id
            )

        replacement.query_task_status.assert_not_awaited()

    async def test_status_timeout_propagation(self):

        task_id, _ = await self.submit_task()

        client = self.get_client(task_id)

        client.query_task_status.side_effect = (
            TimeoutError(
                "Task status query timed out"
            )
        )

        with self.assertRaises(TimeoutError):

            await self.pool.query_task_status(
                task_id,
                timeout=0.1,
                retries=0,
            )

        self.assertIn(
            task_id,
            self.pool.get_active_task_ids(),
        )

    async def test_closed_pool_status_query(self):

        await self.pool.close()

        with self.assertRaisesRegex(
            RuntimeError,
            "Worker pool is closed",
        ):

            await self.pool.query_task_status(
                "unknown-task"
            )


if __name__ == "__main__":

    unittest.main()
