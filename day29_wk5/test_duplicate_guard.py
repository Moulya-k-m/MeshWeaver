
import asyncio

import pytest

from day29_wk5.duplicate_guard import DuplicateExecutionGuard


def test_duplicate_submission_returns_same_task():
    async def scenario():
        guard = DuplicateExecutionGuard()
        calls = 0

        async def submit():
            nonlocal calls
            calls += 1
            return {
                "type": "TASK_ACCEPTED",
                "task_id": "task-001",
            }

        first = await guard.execute("key-001", submit)
        second = await guard.execute("key-001", submit)

        assert first["task_id"] == second["task_id"]
        assert calls == 1

    asyncio.run(scenario())


def test_concurrent_duplicates_execute_once():
    async def scenario():
        guard = DuplicateExecutionGuard()
        calls = 0

        async def submit():
            nonlocal calls
            calls += 1
            await asyncio.sleep(0.05)
            return {
                "type": "TASK_ACCEPTED",
                "task_id": "task-002",
            }

        results = await asyncio.gather(
            guard.execute("key-002", submit),
            guard.execute("key-002", submit),
            guard.execute("key-002", submit),
        )

        assert calls == 1
        assert len({r["task_id"] for r in results}) == 1

    asyncio.run(scenario())


def test_different_keys_create_independent_tasks():
    async def scenario():
        guard = DuplicateExecutionGuard()
        calls = 0

        async def submit():
            nonlocal calls
            calls += 1
            return {
                "type": "TASK_ACCEPTED",
                "task_id": f"task-{calls}",
            }

        first = await guard.execute("key-A", submit)
        second = await guard.execute("key-B", submit)

        assert first["task_id"] != second["task_id"]
        assert calls == 2

    asyncio.run(scenario())


def test_rejected_submission_can_be_retried():
    async def scenario():
        guard = DuplicateExecutionGuard()
        calls = 0

        async def submit():
            nonlocal calls
            calls += 1

            if calls == 1:
                return {"type": "ERROR"}

            return {
                "type": "TASK_ACCEPTED",
                "task_id": "task-retry",
            }

        first = await guard.execute("key-retry", submit)
        second = await guard.execute("key-retry", submit)

        assert first["type"] == "ERROR"
        assert second["task_id"] == "task-retry"
        assert calls == 2

    asyncio.run(scenario())


def test_empty_key_is_rejected():
    async def scenario():
        guard = DuplicateExecutionGuard()

        async def submit():
            return {"type": "TASK_ACCEPTED", "task_id": "x"}

        with pytest.raises(ValueError):
            await guard.execute("", submit)

    asyncio.run(scenario())


def test_failed_submission_is_not_cached():
    async def scenario():
        guard = DuplicateExecutionGuard()

        async def submit():
            raise RuntimeError("temporary failure")

        with pytest.raises(RuntimeError):
            await guard.execute("key-fail", submit)

        assert guard.cached_count() == 0

    asyncio.run(scenario())
