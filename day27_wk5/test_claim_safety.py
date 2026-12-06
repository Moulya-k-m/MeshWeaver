
import asyncio

from day5_wk1.task_store import TaskStore
from day27_wk5.claim_safety import ClaimSafety


def test_current_worker_can_complete_task():
    async def scenario():
        store = TaskStore()
        safety = ClaimSafety(store)

        task_id = await store.add({"operation": "ADD"})
        task = await store.claim("worker-A", timeout=0.1)

        result = await safety.complete(
            task_id, "worker-A", task.claim_id, {"value": 10}
        )

        assert result is True
        assert store.get(task_id).status == "COMPLETED"
        assert store.get(task_id).result == {"value": 10}

    asyncio.run(scenario())


def test_old_worker_cannot_complete_recovered_task():
    async def scenario():
        store = TaskStore(max_retries=2)
        safety = ClaimSafety(store)

        task_id = await store.add({"operation": "ADD"})

        old_task = await store.claim("worker-A", timeout=0.1)
        old_claim = old_task.claim_id

        await store.requeue_from("worker-A")

        new_task = await store.claim("worker-B", timeout=0.1)

        result = await safety.complete(
            task_id, "worker-A", old_claim, {"value": 100}
        )

        assert result is False
        assert new_task.claim_id != old_claim
        assert store.get(task_id).status == "RUNNING"
        assert store.get(task_id).assigned_to == "worker-B"

    asyncio.run(scenario())


def test_old_claim_cannot_fail_new_execution():
    async def scenario():
        store = TaskStore(max_retries=2)
        safety = ClaimSafety(store)

        task_id = await store.add({"operation": "MULTIPLY"})

        old_task = await store.claim("worker-A", timeout=0.1)
        old_claim = old_task.claim_id

        await store.requeue_from("worker-A")
        await store.claim("worker-B", timeout=0.1)

        result = await safety.fail(
            task_id, "worker-A", old_claim, "Old worker failure"
        )

        assert result is False
        assert store.get(task_id).status == "RUNNING"
        assert store.get(task_id).assigned_to == "worker-B"

    asyncio.run(scenario())


def test_duplicate_completion_is_rejected():
    async def scenario():
        store = TaskStore()
        safety = ClaimSafety(store)

        task_id = await store.add({"operation": "ADD"})
        task = await store.claim("worker-A", timeout=0.1)
        claim = task.claim_id

        first = await safety.complete(
            task_id, "worker-A", claim, {"value": 10}
        )

        second = await safety.complete(
            task_id, "worker-A", claim, {"value": 20}
        )

        assert first is True
        assert second is False
        assert store.get(task_id).result == {"value": 10}

    asyncio.run(scenario())


def test_wrong_worker_cannot_complete_task():
    async def scenario():
        store = TaskStore()
        safety = ClaimSafety(store)

        task_id = await store.add({"operation": "ADD"})
        task = await store.claim("worker-A", timeout=0.1)

        result = await safety.complete(
            task_id, "worker-B", task.claim_id, {"value": 10}
        )

        assert result is False
        assert store.get(task_id).status == "RUNNING"

    asyncio.run(scenario())
