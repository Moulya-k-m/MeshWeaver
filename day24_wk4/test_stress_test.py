import asyncio

from day24_wk4.stress_test import run_stress_test
from day5_wk1.task_store import TaskStore


def test_high_volume_task_completion():
    result = asyncio.run(run_stress_test(200, 4))

    assert result["submitted"] == 200
    assert result["completed"] == 200
    assert sum(result["distribution"].values()) == 200


def test_tasks_are_processed_by_multiple_workers():
    result = asyncio.run(run_stress_test(100, 4))

    active_workers = sum(
        count > 0 for count in result["distribution"].values()
    )

    assert result["completed"] == 100
    assert active_workers >= 2


def test_failed_node_tasks_are_reassigned():
    async def scenario():
        store = TaskStore("coordinator", max_retries=2)

        task_id = await store.add({"operation": "RECOVERY_TEST"})

        task = await store.claim("node-A", timeout=0.1)
        assert task.task_id == task_id

        recovered = await store.requeue_from("node-A")
        assert recovered == 1

        task = await store.claim("node-B", timeout=0.1)

        assert task.task_id == task_id
        assert task.assigned_to == "node-B"
        assert task.retries == 1

        await store.complete(task_id, {"success": True})

        assert store.get(task_id).status == "COMPLETED"

    asyncio.run(scenario())


def test_recovery_does_not_requeue_completed_tasks():
    async def scenario():
        store = TaskStore("coordinator")

        task_id = await store.add({"operation": "COMPLETED_TEST"})

        await store.claim("node-A", timeout=0.1)
        await store.complete(task_id, {"success": True})

        recovered = await store.requeue_from("node-A")

        assert recovered == 0
        assert store.get(task_id).status == "COMPLETED"

    asyncio.run(scenario())
