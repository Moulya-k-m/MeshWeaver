
import asyncio
import pytest

from day5_wk1.task_store import TaskStore
from day27_wk5.claim_safety import ClaimSafety
from day31_wk5.worker_failure_simulator import WorkerFailureSimulator

def test_worker_crash_recovers_unfinished_tasks():
    async def scenario():
        store = TaskStore()
        simulator = WorkerFailureSimulator(store)

        task_id = await store.add({"operation": "ADD"})
        await store.claim("worker-A", timeout=0.1)

        result = await simulator.simulate_worker_crash("worker-A")

        task = store.get(task_id)

        assert result["recovered"] == 1
        assert task.status == "PENDING"
        assert task.assigned_to is None
        assert task.claim_id is None
        assert task.retries == 1

    asyncio.run(scenario())

def test_crashed_worker_task_is_reassigned():
    async def scenario():
        store = TaskStore()
        simulator = WorkerFailureSimulator(store)

        task_id = await store.add({"operation": "MULTIPLY"})
        old_task = await store.claim("worker-A", timeout=0.1)
        old_claim = old_task.claim_id

        await simulator.simulate_worker_crash("worker-A")

        new_task = await store.claim("worker-B", timeout=0.1)

        assert new_task.task_id == task_id
        assert new_task.assigned_to == "worker-B"
        assert new_task.claim_id != old_claim

    asyncio.run(scenario())

def test_old_worker_cannot_complete_recovered_task():
    async def scenario():
        store = TaskStore()
        simulator = WorkerFailureSimulator(store)
        safety = ClaimSafety(store)

        task_id = await store.add({"operation": "ADD"})
        old_task = await store.claim("worker-A", timeout=0.1)
        old_claim = old_task.claim_id

        await simulator.simulate_worker_crash("worker-A")
        await store.claim("worker-B", timeout=0.1)

        result = await safety.complete(
            task_id,
            "worker-A",
            old_claim,
            {"value": 100}
        )

        assert result is False
        assert store.get(task_id).assigned_to == "worker-B"

    asyncio.run(scenario())

def test_repeated_worker_crash_does_not_duplicate_tasks():
    async def scenario():
        store = TaskStore()
        simulator = WorkerFailureSimulator(store)

        task_id = await store.add({"operation": "ADD"})
        await store.claim("worker-A", timeout=0.1)

        first = await simulator.simulate_worker_crash("worker-A")
        second = await simulator.simulate_worker_crash("worker-A")

        assert first["recovered"] == 1
        assert second["recovered"] == 0
        assert list(store.pending).count(task_id) == 1

    asyncio.run(scenario())

def test_execution_timeout_recovers_task():
    async def scenario():
        store = TaskStore()
        simulator = WorkerFailureSimulator(
            store,
            timeout_seconds=30
        )

        task_id = await store.add({"operation": "ADD"})
        task = await store.claim("worker-A", timeout=0.1)

        result = await simulator.simulate_execution_timeout(
            now=task.started_at + 60
        )

        assert result["recovered"] == 1
        assert store.get(task_id).status == "PENDING"
        assert store.get(task_id).assigned_to is None
        assert store.get(task_id).claim_id is None

    asyncio.run(scenario())

def test_retry_limit_marks_crashed_worker_task_failed():
    async def scenario():
        store = TaskStore(max_retries=0)
        simulator = WorkerFailureSimulator(store)

        task_id = await store.add({"operation": "ADD"})
        await store.claim("worker-A", timeout=0.1)

        result = await simulator.simulate_worker_crash("worker-A")

        task = store.get(task_id)

        assert result["recovered"] == 0
        assert result["failed"] == 1
        assert task.status == "FAILED"
        assert task.assigned_to is None
        assert task.claim_id is None

    asyncio.run(scenario())

def test_failure_report_tracks_task_states():
    async def scenario():
        store = TaskStore()
        simulator = WorkerFailureSimulator(store)

        await store.add({"operation": "ADD"})
        await store.add({"operation": "MULTIPLY"})

        report = simulator.get_failure_report()

        assert report["total_tasks"] == 2
        assert report["task_counts"]["PENDING"] == 2
        assert report["failure_events"] == 0

    asyncio.run(scenario())

def test_invalid_worker_id_is_rejected():
    async def scenario():
        store = TaskStore()
        simulator = WorkerFailureSimulator(store)

        with pytest.raises(ValueError):
            await simulator.simulate_worker_crash(" ")

    asyncio.run(scenario())