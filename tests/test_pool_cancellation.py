"""Day 24 pool-level cancellation tests."""

import asyncio
import unittest

from unittest.mock import AsyncMock, Mock

from meshweaver.worker_pool import WorkerPool


def square(number):
    return number * number


class PoolCancellationTests(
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

            client.cancel_task = AsyncMock(
                return_value=True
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

        if self.submissions:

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

    async def test_tracked_submission(self):

        task_id, submission = await self.submit_task()

        self.assertEqual(len(task_id), 32)

        self.assertIsInstance(
            submission, asyncio.Task
        )

        self.assertIn(
            task_id, self.pool.task_routes
        )

    async def test_unique_task_ids(self):

        first_id, _ = await self.submit_task()

        second_id, _ = await self.submit_task()

        self.assertNotEqual(
            first_id, second_id
        )

    async def test_task_worker_mapping(self):

        first_id, _ = await self.submit_task()

        second_id, _ = await self.submit_task()

        self.assertEqual(
            self.pool.get_task_worker(first_id),
            9001,
        )

        self.assertEqual(
            self.pool.get_task_worker(second_id),
            9002,
        )

    async def test_active_task_tracking(self):

        task_id, submission = await self.submit_task()

        self.assertIn(
            task_id,
            self.pool.get_active_task_ids(),
        )

        self.gate.set()

        self.assertEqual(await submission, 25)

        await asyncio.sleep(0)

        self.assertNotIn(
            task_id,
            self.pool.get_active_task_ids(),
        )

    async def test_correct_cancellation_routing(self):

        first_id, _ = await self.submit_task()

        second_id, _ = await self.submit_task()

        self.assertTrue(
            await self.pool.cancel_task(second_id)
        )

        first_client = (
            self.pool.workers[9001]["client"]
        )

        second_client = (
            self.pool.workers[9002]["client"]
        )

        first_client.cancel_task.assert_not_awaited()

        second_client.cancel_task.assert_awaited_once_with(
            second_id,
            timeout=1.0,
            retries=2,
        )

    async def test_unknown_task_cancellation(self):

        self.assertFalse(
            await self.pool.cancel_task("unknown")
        )

        self.assertIsNone(
            self.pool.get_task_worker("unknown")
        )

        for entry in self.pool.workers.values():

            entry["client"].cancel_task.assert_not_awaited()

    async def test_invalid_task_id(self):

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

                    await self.pool.cancel_task(
                        task_id
                    )

    async def test_completed_task_cancellation(self):

        task_id, submission = await self.submit_task()

        self.gate.set()

        self.assertEqual(await submission, 25)

        await asyncio.sleep(0)

        self.assertFalse(
            await self.pool.cancel_task(task_id)
        )

        client = self.pool.workers[9001]["client"]

        client.cancel_task.assert_not_awaited()

    async def test_original_client_protection(self):

        task_id, _ = await self.submit_task()

        replacement = Mock()

        replacement.cancel_task = AsyncMock(
            return_value=True
        )

        self.pool.workers[9001]["client"] = replacement

        with self.assertRaisesRegex(
            RuntimeError,
            "Original task connection unavailable",
        ):

            await self.pool.cancel_task(task_id)

        replacement.cancel_task.assert_not_awaited()

    async def test_cancellation_timeout_propagation(self):

        task_id, _ = await self.submit_task()

        client = self.pool.workers[9001]["client"]

        client.cancel_task.side_effect = TimeoutError(
            "Cancellation response timed out"
        )

        with self.assertRaises(TimeoutError):

            await self.pool.cancel_task(
                task_id,
                timeout=0.1,
                retries=0,
            )

        self.assertIn(
            task_id,
            self.pool.get_active_task_ids(),
        )


if __name__ == "__main__":

    unittest.main()
