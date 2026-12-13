import asyncio
import pytest
from meshweaver.tasks import TaskManager


def test_task_lifecycle():
    async def run():
        manager = TaskManager()
        task = await manager.create("add")
        await manager.transition(task.task_id, "scheduled")
        await manager.transition(task.task_id, "running")
        await manager.transition(task.task_id, "completed", result=3)
        result = manager.get(task.task_id)
        assert result["status"] == "completed"
        assert result["result"] == 3
        assert result["started_at"] is not None
        assert result["finished_at"] is not None
    asyncio.run(run())


def test_invalid_task_transition():
    async def run():
        manager = TaskManager()
        task = await manager.create("add")
        with pytest.raises(ValueError):
            await manager.transition(task.task_id, "completed")
    asyncio.run(run())


def test_duplicate_task_id_rejected():
    async def run():
        manager = TaskManager()
        await manager.create("add", "same-id")
        with pytest.raises(ValueError):
            await manager.create("multiply", "same-id")
    asyncio.run(run())
