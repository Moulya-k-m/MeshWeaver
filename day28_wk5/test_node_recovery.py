import asyncio

from day5_wk1.task_store import TaskStore
from day27_wk5.claim_safety import ClaimSafety
from day28_wk5.node_recovery import NodeFailureRecovery


def test_dead_node_tasks_are_recovered():
    async def scenario():
        store = TaskStore()
        recovery = NodeFailureRecovery(store)

        task_id = await store.add({"operation": "ADD"})
        await store.claim("worker-A", timeout=0.1)

        result = await recovery.handle_peer_changes([
            ("worker-A", "SUSPECT", "DEAD")
        ])

        task = store.get(task_id)

        assert result == {"worker-A": 1}
        assert task.status == "PENDING"
        assert task.assigned_to is None
        assert task.retries == 1

    asyncio.run(scenario())


def test_non_dead_peer_changes_are_ignored():
    async def scenario():
        store = TaskStore()
        recovery = NodeFailureRecovery(store)

        task_id = await store.add({"operation": "ADD"})
        await store.claim("worker-A", timeout=0.1)

        result = await recovery.handle_peer_changes([
            ("worker-A", "ALIVE", "SUSPECT")
        ])

        assert result == {}
        assert store.get(task_id).status == "RUNNING"

    asyncio.run(scenario())


def test_duplicate_recovery_does_not_duplicate_task():
    async def scenario():
        store = TaskStore()
        recovery = NodeFailureRecovery(store)

        task_id = await store.add({"operation": "ADD"})
        await store.claim("worker-A", timeout=0.1)

        first = await recovery.recover_node("worker-A")
        second = await recovery.recover_node("worker-A")

        assert first == 1
        assert second == 0
        assert list(store.pending).count(task_id) == 1

    asyncio.run(scenario())


def test_retry_limit_marks_task_failed():
    async def scenario():
        store = TaskStore(max_retries=0)
        recovery = NodeFailureRecovery(store)

        task_id = await store.add({"operation": "ADD"})
        await store.claim("worker-A", timeout=0.1)

        result = await recovery.recover_node("worker-A")

        task = store.get(task_id)

        assert result == 0
        assert task.status == "FAILED"
        assert task.assigned_to is None
        assert "Recovery limit exhausted" in task.error

    asyncio.run(scenario())


def test_old_worker_claim_cannot_complete_recovered_task():
    async def scenario():
        store = TaskStore()
        recovery = NodeFailureRecovery(store)
        safety = ClaimSafety(store)

        task_id = await store.add({"operation": "ADD"})

        old_task = await store.claim("worker-A", timeout=0.1)
        old_claim = old_task.claim_id

        await recovery.recover_node("worker-A")

        new_task = await store.claim("worker-B", timeout=0.1)

        result = await safety.complete(
            task_id,
            "worker-A",
            old_claim,
            {"value": 100}
        )

        assert result is False
        assert new_task.claim_id != old_claim
        assert store.get(task_id).status == "RUNNING"
        assert store.get(task_id).assigned_to == "worker-B"

    asyncio.run(scenario())