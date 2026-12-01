import asyncio
import sys
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "day5_wk1")
)

from task_store import TaskStore


def run(coro):
    return asyncio.run(coro)


def test_failed_node_tasks_are_requeued():
    async def scenario():
        store = TaskStore("node-A", max_retries=2)

        task_id = await store.add({"operation": "ADD"})

        task = await store.claim("node-B", timeout=0.1)

        assert task.task_id == task_id

        recovered = await store.requeue_from("node-B")

        assert recovered == 1

        task = store.get(task_id)

        assert task.status == "PENDING"
        assert task.assigned_to is None
        assert task.retries == 1

    run(scenario())


def test_recovered_task_can_be_claimed_again():
    async def scenario():
        store = TaskStore("node-A", max_retries=2)

        task_id = await store.add({"operation": "MULTIPLY"})

        await store.claim("node-B", timeout=0.1)
        await store.requeue_from("node-B")

        task = await store.claim("node-C", timeout=0.1)

        assert task.task_id == task_id
        assert task.status == "RUNNING"
        assert task.assigned_to == "node-C"
        assert task.retries == 1

    run(scenario())


def test_recovery_respects_maximum_retries():
    async def scenario():
        store = TaskStore("node-A", max_retries=2)

        task_id = await store.add({"operation": "ADD"})

        for node_id in ("node-B", "node-C"):
            task = await store.claim(node_id, timeout=0.1)

            assert task.task_id == task_id

            recovered = await store.requeue_from(node_id)

            assert recovered == 1

        task = await store.claim("node-D", timeout=0.1)

        assert task.task_id == task_id

        recovered = await store.requeue_from("node-D")

        assert recovered == 0

        task = store.get(task_id)

        assert task.status == "FAILED"
        assert task.retries == 2
        assert task.assigned_to is None
        assert "Recovery limit exhausted" in task.error

    run(scenario())


def test_recovery_ignores_tasks_assigned_to_other_nodes():
    async def scenario():
        store = TaskStore("node-A")

        task_id = await store.add({"operation": "ADD"})

        await store.claim("node-B", timeout=0.1)

        recovered = await store.requeue_from("node-C")

        assert recovered == 0
        assert store.get(task_id).status == "RUNNING"
        assert store.get(task_id).assigned_to == "node-B"

    run(scenario())


def test_recovery_ignores_completed_tasks():
    async def scenario():
        store = TaskStore("node-A")

        task_id = await store.add({"operation": "ADD"})

        await store.claim("node-B", timeout=0.1)
        await store.complete(task_id, {"ok": True, "value": 10})

        recovered = await store.requeue_from("node-B")

        assert recovered == 0
        assert store.get(task_id).status == "COMPLETED"

    run(scenario())