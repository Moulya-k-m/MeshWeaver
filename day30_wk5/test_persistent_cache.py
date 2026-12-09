import asyncio
import pytest

from day29_wk5.duplicate_guard import DuplicateExecutionGuard
def test_cache_survives_restart(tmp_path):
    async def scenario():
        journal = tmp_path / "duplicate_requests.jsonl"

        guard1 = DuplicateExecutionGuard(str(journal))

        async def submit():
            return {
                "type": "TASK_ACCEPTED",
                "task_id": "task-persistent",
            }

        first = await guard1.execute("key-persistent", submit)

        guard2 = DuplicateExecutionGuard(str(journal))
        calls = 0

        async def duplicate_submit():
            nonlocal calls
            calls += 1
            return {"type": "TASK_ACCEPTED", "task_id": "wrong"}

        second = await guard2.execute("key-persistent", duplicate_submit)

        assert first == second
        assert calls == 0
        assert guard2.cached_count() == 1

    asyncio.run(scenario())


def test_corrupted_journal_entries_are_ignored(tmp_path):
    journal = tmp_path / "duplicate_requests.jsonl"
    journal.write_text(
        '{"invalid json\n'
        '{"op":"cache","key":"valid","response":'
        '{"type":"TASK_ACCEPTED","task_id":"task-1"}}\n',
        encoding="utf-8",
    )

    guard = DuplicateExecutionGuard(str(journal))

    assert guard.cached_count() == 1


def test_persistent_cache_does_not_store_rejected_responses(tmp_path):
    async def scenario():
        journal = tmp_path / "duplicate_requests.jsonl"
        guard = DuplicateExecutionGuard(str(journal))

        async def submit():
            return {"type": "ERROR"}

        await guard.execute("key-error", submit)

        restored = DuplicateExecutionGuard(str(journal))

        assert restored.cached_count() == 0

    asyncio.run(scenario())
