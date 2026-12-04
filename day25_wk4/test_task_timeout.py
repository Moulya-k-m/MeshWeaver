
import asyncio
import pytest

from day5_wk1.task_store import TaskStore
from day25_wk4.task_timeout import TaskTimeoutManager


def test_timed_out_task_is_requeued():
    async def scenario():
        store = TaskStore(max_retries=2)
        task_id = await store.add({"operation": "ADD"})

        task = await store.claim("node-A", timeout=0.1)
        task.started_at -= 60

        manager = TaskTimeoutManager(store, timeout_seconds=30)
        recovered = await manager.check_once()

        assert recovered == 1
        assert store.get(task_id).status == "PENDING"
        assert store.get(task_id).assigned_to is None
        assert store.get(task_id).retries == 1

    asyncio.run(scenario())


def test_non_timed_out_task_is_not_requeued():
    async def scenario():
        store = TaskStore()
        task_id = await store.add({"operation": "ADD"})

        await store.claim("node-A", timeout=0.1)

        manager = TaskTimeoutManager(store, timeout_seconds=30)
        recovered = await manager.check_once()

        assert recovered == 0
        assert store.get(task_id).status == "RUNNING"

    asyncio.run(scenario())


def test_timed_out_task_can_be_claimed_by_another_worker():
    async def scenario():
        store = TaskStore(max_retries=2)
        task_id = await store.add({"operation": "MULTIPLY"})

        task = await store.claim("node-A", timeout=0.1)
        task.started_at -= 60

        manager = TaskTimeoutManager(store, timeout_seconds=30)
        await manager.check_once()

        recovered_task = await store.claim("node-B", timeout=0.1)

        assert recovered_task.task_id == task_id
        assert recovered_task.status == "RUNNING"
        assert recovered_task.assigned_to == "node-B"
        assert recovered_task.retries == 1

    asyncio.run(scenario())


def test_timeout_respects_maximum_retries():
    async def scenario():
        store = TaskStore(max_retries=1)
        task_id = await store.add({"operation": "ADD"})

        task = await store.claim("node-A", timeout=0.1)
        task.started_at -= 60

        manager = TaskTimeoutManager(store, timeout_seconds=30)

        assert await manager.check_once() == 1

        task = await store.claim("node-B", timeout=0.1)
        task.started_at -= 60

        assert await manager.check_once() == 0

        failed_task = store.get(task_id)

        assert failed_task.status == "FAILED"
        assert failed_task.retries == 1
        assert failed_task.assigned_to is None
        assert "retry limit exhausted" in failed_task.error

    asyncio.run(scenario())


def test_completed_task_is_not_requeued():
    async def scenario():
        store = TaskStore()
        task_id = await store.add({"operation": "ADD"})

        await store.claim("node-A", timeout=0.1)
        await store.complete(task_id, {"result": 10})

        manager = TaskTimeoutManager(store, timeout_seconds=30)
        recovered = await manager.check_once()

        assert recovered == 0
        assert store.get(task_id).status == "COMPLETED"

    asyncio.run(scenario())


def test_invalid_timeout_is_rejected():
    store = TaskStore()

    with pytest.raises(ValueError):
        TaskTimeoutManager(store, timeout_seconds=0)

    with pytest.raises(ValueError):
        TaskTimeoutManager(store, timeout_seconds=-5)

    with pytest.raises(ValueError):
        TaskTimeoutManager(store, timeout_seconds=True)
