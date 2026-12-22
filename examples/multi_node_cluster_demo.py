"""Self-contained multi-node P2P cluster demonstration for MeshWeaver."""
import asyncio
import json

from meshweaver import MeshNode, RetryPolicy, TaskPriority


def square_sum(*values):
    return sum(v * v for v in values)


def fibonacci(n):
    a, b = 0, 1
    for _ in range(int(n)):
        a, b = b, a + b
    return a


async def main():
    print("=== Starting 4-Node MeshWeaver P2P Cluster ===")
    coord = MeshNode(port=0, node_id="coordinator", capabilities=["orchestration"])
    worker_a = MeshNode(port=0, node_id="worker-alpha", capabilities=["math", "cpu"])
    worker_b = MeshNode(port=0, node_id="worker-beta", capabilities=["math", "fast"])
    worker_c = MeshNode(port=0, node_id="worker-gamma", capabilities=["analytics"])

    for w in (worker_a, worker_b, worker_c):
        w.register_task("square_sum", square_sum)
        w.register_task("fibonacci", fibonacci)

    try:
        await worker_a.start()
        await worker_b.start()
        await worker_c.start()
        await coord.start()

        # Bootstrap discovery: workers join through coordinator (and discover each other)
        await worker_a.join_network("127.0.0.1", coord.port, "coordinator")
        await worker_b.join_network("127.0.0.1", coord.port, "coordinator")
        await worker_c.join_network("127.0.0.1", coord.port, "coordinator")
        await coord.broadcast_resource_update()

        print(f"Coordinator peers discovered: {[p.node_id for p in coord.get_peers()]}")
        print(f"Worker-alpha peers discovered: {[p.node_id for p in worker_a.get_peers()]}")

        # 1. Built-in & registered task execution across peers
        r1 = await coord.submit_task("add", [10, 20, 30])
        r2 = await coord.submit_task("square_sum", [3, 4, 5], priority=TaskPriority.HIGH)
        r3 = await coord.submit_task(
            "fibonacci",
            [12],
            required_capabilities=["fast"],
            idempotency_key="demo-fib-12",
        )
        print(f"Task results -> add={r1}, square_sum={r2}, fibonacci(12)={r3}")

        # 2. Simulate graceful worker departure + automatic failover retry
        print("\n=== Simulating Graceful Shutdown of worker-alpha ===")
        await worker_a.stop()
        r4 = await coord.submit_task(
            "square_sum",
            [6, 8],
            retry_policy=RetryPolicy(max_retries=3, backoff_base=0.01),
        )
        print(f"Failover task result={r4} (executed by {coord.list_tasks()[0]['executor']})")

        # 3. Print live metrics & topology
        print("\n=== Cluster Metrics ===")
        print(json.dumps(coord.get_task_metrics(), indent=2))
        print("\n=== Topology Snapshot ===")
        print(json.dumps(coord.get_topology(), indent=2))
    finally:
        print("\n=== Graceful Cluster Shutdown ===")
        await coord.stop()
        await worker_c.stop()
        await worker_b.stop()
        await worker_a.stop()


if __name__ == "__main__":
    asyncio.run(main())
