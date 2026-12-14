
"""Register the same trusted function on both nodes before remote execution."""

import asyncio
from meshweaver import MeshNode


def square_sum(*values):
    return sum(value * value for value in values)


async def main():
    worker = MeshNode(port=18889, node_id="worker")
    client = MeshNode(port=18888, node_id="client")

    worker.register_task("square_sum", square_sum)
    client.register_task("square_sum", square_sum)

    await worker.start()
    await client.start()

    try:
        await client.join_network(
            "127.0.0.1",
            18889,
            "worker"
        )

        client.scheduler.update_peer_load("worker", 5, 10)

        result = await client.submit_task(
            "square_sum",
            [3, 4, 5]
        )

        print("\n========== TASK RESULT ==========")
        print("Remote result:", result)

        print("\n========== CLIENT TASK HISTORY ==========")
        for task in client.list_tasks():
            print(task)

        print("\n========== WORKER TASK HISTORY ==========")
        for task in worker.list_tasks():
            print(task)

    finally:
        await client.stop()
        await worker.stop()


if __name__ == "__main__":
    asyncio.run(main())
