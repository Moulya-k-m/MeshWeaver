"""Tests for persistent task history."""

import asyncio
import sqlite3
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory

from meshweaver.broker import Worker
from meshweaver.task_storage import TaskStorage
from meshweaver.worker_pool import WorkerPool


def square(number):
    return number * number


async def slow_square(number):
    await asyncio.sleep(10)
    return number * number


async def failing_task():
    raise ValueError("Intentional persistence test failure")


class TaskStorageTests(unittest.TestCase):

    def setUp(self):

        self.directory = TemporaryDirectory()

        self.addCleanup(
            self.directory.cleanup
        )

        self.database = (
            Path(self.directory.name)
            / "history.db"
        )

        self.storage = TaskStorage(
            self.database
        )

    def test_database_initialization(self):

        self.assertTrue(
            self.database.exists()
        )

        self.assertEqual(
            self.storage.get_statistics(),
            {
                "SUBMITTED": 0,
                "COMPLETED": 0,
                "FAILED": 0,
                "CANCELLED": 0,
                "total": 0,
            },
        )

    def test_submission_recording(self):

        self.storage.record_submission(
            "task-001",
            9001,
        )

        record = self.storage.get_task(
            "task-001"
        )

        self.assertEqual(
            record["task_id"],
            "task-001",
        )

        self.assertEqual(
            record["worker_port"],
            9001,
        )

        self.assertEqual(
            record["state"],
            "SUBMITTED",
        )

        self.assertIsNotNone(
            record["submitted_at"]
        )

        self.assertIsNone(
            record["completed_at"]
        )

        self.assertIsNone(
            record["error"]
        )

    def test_successful_completion(self):

        self.storage.record_submission(
            "task-002",
            9001,
        )

        updated = self.storage.record_completion(
            "task-002",
            "COMPLETED",
        )

        self.assertTrue(updated)

        record = self.storage.get_task(
            "task-002"
        )

        self.assertEqual(
            record["state"],
            "COMPLETED",
        )

        self.assertIsNotNone(
            record["completed_at"]
        )

        self.assertIsNone(
            record["error"]
        )

    def test_failed_and_cancelled_outcomes(self):

        self.storage.record_submission(
            "failed-task",
            9001,
        )

        self.storage.record_submission(
            "cancelled-task",
            9002,
        )

        self.assertTrue(
            self.storage.record_completion(
                "failed-task",
                "FAILED",
                "ValueError: Invalid input",
            )
        )

        self.assertTrue(
            self.storage.record_completion(
                "cancelled-task",
                "CANCELLED",
                "Task cancelled",
            )
        )

        failed = self.storage.get_task(
            "failed-task"
        )

        cancelled = self.storage.get_task(
            "cancelled-task"
        )

        self.assertEqual(
            failed["state"],
            "FAILED",
        )

        self.assertEqual(
            failed["error"],
            "ValueError: Invalid input",
        )

        self.assertEqual(
            cancelled["state"],
            "CANCELLED",
        )

        self.assertEqual(
            cancelled["error"],
            "Task cancelled",
        )

    def test_database_reopening(self):

        self.storage.record_submission(
            "persistent-task",
            9001,
        )

        self.storage.record_completion(
            "persistent-task",
            "COMPLETED",
        )

        original = self.storage.get_task(
            "persistent-task"
        )

        reopened = TaskStorage(
            self.database
        )

        self.assertEqual(
            reopened.get_task(
                "persistent-task"
            ),
            original,
        )

        self.assertEqual(
            reopened.get_statistics()["total"],
            1,
        )

    def test_history_filtering_and_statistics(self):

        states = [
            "COMPLETED",
            "COMPLETED",
            "FAILED",
            "CANCELLED",
            "SUBMITTED",
        ]

        for index, state in enumerate(states):

            task_id = f"history-{index}"

            self.storage.record_submission(
                task_id,
                9001,
            )

            if state != "SUBMITTED":

                self.storage.record_completion(
                    task_id,
                    state,
                )

        completed = self.storage.list_tasks(
            state="COMPLETED"
        )

        self.assertEqual(
            len(completed),
            2,
        )

        self.assertTrue(
            all(
                record["state"] == "COMPLETED"
                for record in completed
            )
        )

        self.assertEqual(
            len(
                self.storage.list_tasks(
                    limit=2
                )
            ),
            2,
        )

        self.assertEqual(
            self.storage.get_statistics(),
            {
                "SUBMITTED": 1,
                "COMPLETED": 2,
                "FAILED": 1,
                "CANCELLED": 1,
                "total": 5,
            },
        )

    def test_invalid_input_validation(self):

        for task_id in [
            "",
            None,
            123,
            "x" * 65,
        ]:

            with self.subTest(task_id=task_id):

                with self.assertRaises(ValueError):

                    self.storage.record_submission(
                        task_id,
                        9001,
                    )

        for port in [
            0,
            -1,
            65536,
            True,
            "9001",
        ]:

            with self.subTest(port=port):

                with self.assertRaises(ValueError):

                    self.storage.record_submission(
                        "valid-task",
                        port,
                    )

        for limit in [
            0,
            -1,
            True,
            1.5,
        ]:

            with self.subTest(limit=limit):

                with self.assertRaises(ValueError):

                    self.storage.list_tasks(
                        limit=limit
                    )

        with self.assertRaises(ValueError):

            self.storage.list_tasks(
                state="UNKNOWN"
            )

        with self.assertRaises(ValueError):

            self.storage.record_completion(
                "valid-task",
                "RUNNING",
            )

        for database in [
            "",
            None,
            ":memory:",
        ]:

            with self.subTest(database=database):

                with self.assertRaises(ValueError):

                    TaskStorage(database)

    def test_duplicate_and_terminal_protection(self):

        self.storage.record_submission(
            "protected-task",
            9001,
        )

        with self.assertRaises(
            sqlite3.IntegrityError
        ):

            self.storage.record_submission(
                "protected-task",
                9002,
            )

        self.assertTrue(
            self.storage.record_completion(
                "protected-task",
                "COMPLETED",
            )
        )

        self.assertFalse(
            self.storage.record_completion(
                "protected-task",
                "FAILED",
            )
        )

        self.assertEqual(
            self.storage.get_task(
                "protected-task"
            )["state"],
            "COMPLETED",
        )

        self.assertIsNone(
            self.storage.get_task(
                "unknown-task"
            )
        )

        self.assertFalse(
            self.storage.record_completion(
                "unknown-task",
                "COMPLETED",
            )
        )


class WorkerPoolPersistenceTests(
    unittest.IsolatedAsyncioTestCase
):

    async def test_optional_persistence_configuration(
        self
    ):

        pool = WorkerPool()

        try:

            status = pool.get_persistence_status()

            self.assertFalse(
                status["enabled"]
            )

            self.assertIsNone(
                status["database_path"]
            )

            self.assertIsNone(
                status["statistics"]
            )

            self.assertEqual(
                status["storage_errors"],
                0,
            )

            with self.assertRaises(RuntimeError):

                pool.get_persisted_task(
                    "unknown-task"
                )

            with self.assertRaises(RuntimeError):

                pool.list_persisted_tasks()

        finally:

            await pool.close()

    async def test_multi_worker_persistence(self):

        with TemporaryDirectory() as directory:

            database = (
                Path(directory)
                / "pool-history.db"
            )

            pool = WorkerPool(
                history_limit=1,
                database_path=database,
            )

            workers = []
            submissions = []

            try:

                loop = asyncio.get_running_loop()

                for _ in range(2):

                    transport, worker = (
                        await loop.create_datagram_endpoint(
                            lambda: Worker(
                                max_concurrent=2,
                                max_queue=10,
                            ),
                            local_addr=(
                                "127.0.0.1",
                                0,
                            ),
                        )
                    )

                    workers.append(worker)

                    port = transport.get_extra_info(
                        "sockname"
                    )[1]

                    await pool.add_worker(port)

                health = await pool.check_workers()

                self.assertEqual(
                    len(health),
                    2,
                )

                self.assertTrue(
                    all(health.values())
                )

                first_id, first = (
                    await pool.submit_tracked(
                        square,
                        5,
                        timeout=5,
                    )
                )

                submissions.append(first)

                second_id, second = (
                    await pool.submit_tracked(
                        square,
                        6,
                        timeout=5,
                    )
                )

                submissions.append(second)

                self.assertEqual(
                    await asyncio.gather(
                        first,
                        second,
                    ),
                    [25, 36],
                )

                await asyncio.sleep(0)

                first_record = (
                    pool.get_persisted_task(
                        first_id
                    )
                )

                second_record = (
                    pool.get_persisted_task(
                        second_id
                    )
                )

                self.assertEqual(
                    first_record["state"],
                    "COMPLETED",
                )

                self.assertEqual(
                    second_record["state"],
                    "COMPLETED",
                )

                self.assertNotEqual(
                    first_record["worker_port"],
                    second_record["worker_port"],
                )

                failed_id, failed = (
                    await pool.submit_tracked(
                        failing_task,
                        timeout=5,
                        retries=0,
                    )
                )

                submissions.append(failed)

                with self.assertRaises(RuntimeError):

                    await failed

                await asyncio.sleep(0)

                failed_record = (
                    pool.get_persisted_task(
                        failed_id
                    )
                )

                self.assertEqual(
                    failed_record["state"],
                    "FAILED",
                )

                self.assertIn(
                    "Intentional persistence test failure",
                    failed_record["error"],
                )

                cancelled_id, cancelled = (
                    await pool.submit_tracked(
                        slow_square,
                        7,
                        timeout=15,
                        retries=0,
                    )
                )

                submissions.append(cancelled)

                self.assertEqual(
                    pool.get_persisted_task(
                        cancelled_id
                    )["state"],
                    "SUBMITTED",
                )

                deadline = loop.time() + 5

                while True:

                    status = (
                        await pool.query_task_status(
                            cancelled_id,
                            timeout=0.5,
                            retries=0,
                        )
                    )

                    if (
                        status is not None
                        and status["state"] == "RUNNING"
                    ):

                        break

                    if loop.time() >= deadline:

                        self.fail(
                            "Task did not reach RUNNING"
                        )

                    await asyncio.sleep(0.02)

                self.assertTrue(
                    await pool.cancel_task(
                        cancelled_id
                    )
                )

                with self.assertRaises(RuntimeError):

                    await cancelled

                await asyncio.sleep(0)

                self.assertEqual(
                    pool.get_persisted_task(
                        cancelled_id
                    )["state"],
                    "CANCELLED",
                )

                self.assertIsNone(
                    pool.get_task_worker(
                        first_id
                    )
                )

                self.assertIsNotNone(
                    pool.get_persisted_task(
                        first_id
                    )
                )

                expected = {
                    "SUBMITTED": 0,
                    "COMPLETED": 2,
                    "FAILED": 1,
                    "CANCELLED": 1,
                    "total": 4,
                }

                self.assertEqual(
                    pool.get_persistence_status()[
                        "statistics"
                    ],
                    expected,
                )

                self.assertEqual(
                    pool.get_persistence_status()[
                        "storage_errors"
                    ],
                    0,
                )

                await pool.close()

                reopened_pool = WorkerPool(
                    database_path=database
                )

                try:

                    self.assertEqual(
                        reopened_pool.get_persistence_status()[
                            "statistics"
                        ],
                        expected,
                    )

                    self.assertEqual(
                        reopened_pool.get_persisted_task(
                            first_id
                        )["state"],
                        "COMPLETED",
                    )

                    self.assertIsNone(
                        reopened_pool.get_task_worker(
                            first_id
                        )
                    )

                    self.assertEqual(
                        len(
                            reopened_pool.list_persisted_tasks()
                        ),
                        4,
                    )

                finally:

                    await reopened_pool.close()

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
