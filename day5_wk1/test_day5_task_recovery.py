
import asyncio
import tempfile
from pathlib import Path

try:
    from .task_store import TaskStore
except ImportError:
    from task_store import TaskStore


async def main(journal_path):

    store = TaskStore(
        node_id="NODE_A",
        journal_path=str(journal_path)
    )

    task_id = await store.add(
        {
            "operation": "addition",
            "a": 10,
            "b": 20
        },
        task_id="T201"
    )

    print("Task added:", task_id)

    task = await store.claim("WORKER_1", timeout=2)

    assert task is not None
    assert task.task_id == "T201"
    assert task.status == "RUNNING"

    print("Task claimed:", task.task_id)
    print("Task status:", task.status)

    store.close()

    new_store = TaskStore(
        node_id="NODE_A",
        journal_path=str(journal_path)
    )

    recovered_task = new_store.get(task_id)

    assert recovered_task is not None
    assert recovered_task.task_id == "T201"
    assert recovered_task.status == "PENDING"
    assert recovered_task.assigned_to is None
    assert task_id in new_store.pending

    print("\nNode restarted successfully!")
    print("Recovered task:", recovered_task.task_id)
    print("Recovered status:", recovered_task.status)
    print("Recovered count:", new_store.recovered_count)

    new_store.close()

    print("\nTASK RECOVERY TEST PASSED!")


def test_task_recovery():

    with tempfile.TemporaryDirectory() as temp_dir:
        journal_path = Path(temp_dir) / "task_journal.jsonl"
        asyncio.run(main(journal_path))


if __name__ == "__main__":
    test_task_recovery()
