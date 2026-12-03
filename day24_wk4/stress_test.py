import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "day5_wk1"))

from task_store import TaskStore


async def run_stress_test(task_count=200, worker_count=4):
    if task_count < 1 or worker_count < 1:
        raise ValueError("Task and worker counts must be positive")

    store = TaskStore("coordinator", max_retries=2)
    task_ids = []

    for number in range(task_count):
        task_id = await store.add({
            "operation": "STRESS_TEST",
            "number": number
        })
        task_ids.append(task_id)

    distribution = {
        f"node-{number}": 0
        for number in range(1, worker_count + 1)
    }

    async def worker(node_id):
        while True:
            task = await store.claim(node_id, timeout=0.1)

            if task is None:
                return

            await store.complete(
                task.task_id,
                {"worker": node_id, "success": True}
            )

            distribution[node_id] += 1
            await asyncio.sleep(0)

    started = time.perf_counter()

    await asyncio.gather(*[
        worker(node_id)
        for node_id in distribution
    ])

    elapsed = time.perf_counter() - started

    completed = sum(
        1 for task_id in task_ids
        if store.get(task_id).status == "COMPLETED"
    )

    return {
        "submitted": task_count,
        "completed": completed,
        "workers": worker_count,
        "distribution": distribution,
        "elapsed_seconds": round(elapsed, 4),
        "tasks_per_second": round(completed / elapsed, 2)
        if elapsed else 0
    }


if __name__ == "__main__":
    result = asyncio.run(run_stress_test())

    print("\nMESHWEAVER DAY 24 STRESS TEST")
    print("-" * 35)

    for key, value in result.items():
        print(f"{key}: {value}")

    print("-" * 35)
    print("RESULT:", "PASSED" if result["submitted"] == result["completed"] else "FAILED")
