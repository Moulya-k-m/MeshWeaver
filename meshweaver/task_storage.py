"""Persistent submission history for MeshWeaver."""

import sqlite3

from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


class TaskStorage:
    """Store tracked submission metadata in SQLite."""

    TERMINAL_STATES = {
        "COMPLETED",
        "FAILED",
        "CANCELLED",
    }

    def __init__(self, database_path):

        if not isinstance(database_path, (str, Path)):
            raise ValueError("Invalid database path")

        if not str(database_path).strip():
            raise ValueError("Invalid database path")

        if str(database_path) == ":memory:":
            raise ValueError("A persistent file path is required")

        self.database_path = Path(database_path).resolve()

        self.database_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self._initialize()

    @staticmethod
    def now():
        return datetime.now(timezone.utc).isoformat()

    @contextmanager
    def _connect(self):

        connection = sqlite3.connect(
            str(self.database_path),
            timeout=5.0,
        )

        connection.row_factory = sqlite3.Row

        try:
            with connection:
                yield connection

        finally:
            connection.close()

    def _initialize(self):

        with self._connect() as connection:

            connection.execute("""
                CREATE TABLE IF NOT EXISTS task_history (
                    task_id TEXT PRIMARY KEY,
                    worker_port INTEGER NOT NULL,
                    state TEXT NOT NULL CHECK (
                        state IN (
                            'SUBMITTED',
                            'COMPLETED',
                            'FAILED',
                            'CANCELLED'
                        )
                    ),
                    submitted_at TEXT NOT NULL,
                    completed_at TEXT,
                    error TEXT
                )
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_task_history_state
                ON task_history(state)
            """)

    @staticmethod
    def _validate_task_id(task_id):

        if (
            not isinstance(task_id, str)
            or not 0 < len(task_id) <= 64
        ):
            raise ValueError("Invalid task id")

    def record_submission(self, task_id, worker_port):

        self._validate_task_id(task_id)

        if (
            isinstance(worker_port, bool)
            or not isinstance(worker_port, int)
            or not 1 <= worker_port <= 65535
        ):
            raise ValueError("Invalid worker port")

        with self._connect() as connection:

            connection.execute("""
                INSERT INTO task_history (
                    task_id,
                    worker_port,
                    state,
                    submitted_at
                )
                VALUES (?, ?, ?, ?)
            """, (
                task_id,
                worker_port,
                "SUBMITTED",
                self.now(),
            ))

    def record_completion(
        self,
        task_id,
        state,
        error=None,
    ):

        self._validate_task_id(task_id)

        if state not in self.TERMINAL_STATES:
            raise ValueError("Invalid terminal state")

        with self._connect() as connection:

            cursor = connection.execute("""
                UPDATE task_history
                SET state = ?,
                    completed_at = ?,
                    error = ?
                WHERE task_id = ?
                AND state = 'SUBMITTED'
            """, (
                state,
                self.now(),
                error,
                task_id,
            ))

            return cursor.rowcount == 1

    def get_task(self, task_id):

        self._validate_task_id(task_id)

        with self._connect() as connection:

            record = connection.execute("""
                SELECT *
                FROM task_history
                WHERE task_id = ?
            """, (task_id,)).fetchone()

            return dict(record) if record else None

    def list_tasks(self, state=None, limit=100):

        if (
            isinstance(limit, bool)
            or not isinstance(limit, int)
            or limit < 1
        ):
            raise ValueError("Invalid history limit")

        if state is not None and state not in (
            self.TERMINAL_STATES | {"SUBMITTED"}
        ):
            raise ValueError("Invalid task state")

        with self._connect() as connection:

            if state is None:

                records = connection.execute("""
                    SELECT *
                    FROM task_history
                    ORDER BY submitted_at DESC, task_id DESC
                    LIMIT ?
                """, (limit,)).fetchall()

            else:

                records = connection.execute("""
                    SELECT *
                    FROM task_history
                    WHERE state = ?
                    ORDER BY submitted_at DESC, task_id DESC
                    LIMIT ?
                """, (state, limit)).fetchall()

            return [
                dict(record)
                for record in records
            ]

    def get_statistics(self):

        statistics = {
            "SUBMITTED": 0,
            "COMPLETED": 0,
            "FAILED": 0,
            "CANCELLED": 0,
        }

        with self._connect() as connection:

            records = connection.execute("""
                SELECT state, COUNT(*) AS total
                FROM task_history
                GROUP BY state
            """).fetchall()

            for record in records:

                statistics[record["state"]] = record["total"]

        statistics["total"] = sum(statistics.values())

        return statistics
