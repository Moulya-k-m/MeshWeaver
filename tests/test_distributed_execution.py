"""End-to-end multi-node distributed execution, fault-tolerance, and lifecycle tests."""
import asyncio
import time
import pytest

from meshweaver import MeshNode, RetryPolicy, TaskPriority


def test_three_node_discovery_and_port_zero_binding():
    async def scenario():
        node_a = MeshNode(port=0, node_id="node-A")
        node_b = MeshNode(port=0, node_id="node-B")
        node_c = MeshNode(port=0, node_id="node-C")

        try:
            await node_a.start()
            await node_b.start()
            await node_c.start()

            assert node_a.port > 0
            assert node_b.port > 0
            assert node_c.port > 0

            await node_b.join_network("127.0.0.1", node_a.port, "node-A")
            await node_c.join_network("127.0.0.1", node_a.port, "node-A")

            # Node C should discover Node B through Node A without manual peer addition
            c_peer_ids = {p.node_id for p in node_c.get_peers()}
            b_peer_ids = {p.node_id for p in node_b.get_peers()}
            a_peer_ids = {p.node_id for p in node_a.get_peers()}

            assert {"node-B", "node-C"} <= a_peer_ids
            assert {"node-A", "node-C"} <= b_peer_ids
            assert {"node-A", "node-B"} <= c_peer_ids
        finally:
            await node_c.stop()
            await node_b.stop()
            await node_a.stop()

    asyncio.run(scenario())


def test_concurrent_execution_across_multiple_workers_and_async_tasks():
    async def scenario():
        client = MeshNode(port=0, node_id="coord")
        worker_1 = MeshNode(port=0, node_id="worker-1", max_concurrent_tasks=4)
        worker_2 = MeshNode(port=0, node_id="worker-2", max_concurrent_tasks=4)

        async def async_double(x):
            await asyncio.sleep(0.02)
            return x * 2

        worker_1.register_task("async_double", async_double)
        worker_2.register_task("async_double", async_double)

        try:
            await worker_1.start()
            await worker_2.start()
            await client.start()

            await client.join_network("127.0.0.1", worker_1.port, "worker-1")
            await client.join_network("127.0.0.1", worker_2.port, "worker-2")

            client.scheduler.update_peer_load("worker-1", 10, 20, max_concurrent_tasks=4)
            client.scheduler.update_peer_load("worker-2", 12, 20, max_concurrent_tasks=4)

            results = await asyncio.gather(
                *[client.submit_task("async_double", [i]) for i in range(8)]
            )
            assert results == [i * 2 for i in range(8)]

            # Both workers should have tracked completed tasks in their own history
            assert len(worker_1.list_tasks()) + len(worker_2.list_tasks()) == 8
            for record in client.list_tasks():
                assert record["status"] == "completed"
                assert record["executor"] in {"worker-1", "worker-2"}
                assert record["execution_time_ms"] is not None
        finally:
            await client.stop()
            await worker_2.stop()
            await worker_1.stop()

    asyncio.run(scenario())


def test_worker_failure_retry_and_graceful_leave():
    async def scenario():
        client = MeshNode(port=0, node_id="client")
        dead_worker = MeshNode(port=0, node_id="dead-worker")
        healthy_worker = MeshNode(port=0, node_id="healthy-worker")

        try:
            await dead_worker.start()
            await healthy_worker.start()
            await client.start()

            await client.join_network("127.0.0.1", dead_worker.port, "dead-worker")
            await client.join_network("127.0.0.1", healthy_worker.port, "healthy-worker")

            # Seed dead_worker with lower CPU so scheduler tries it first
            client.scheduler.update_peer_load("dead-worker", 5, 10)
            client.scheduler.update_peer_load("healthy-worker", 40, 20)

            # Stop dead_worker gracefully -> sends peer_leave -> marks offline
            await dead_worker.stop()
            assert client.peer_registry.get_health("dead-worker").status == "offline"

            # Even if scheduler was manually told dead-worker was available, retry falls back to healthy-worker
            client.scheduler.set_peer_availability("dead-worker", True)
            result = await client.submit_task(
                "add",
                [10, 15],
                retry_policy=RetryPolicy(max_retries=3, backoff_base=0.01),
            )
            assert result == 25
            latest = client.list_tasks()[0]
            assert latest["executor"] == "healthy-worker"
            assert latest["attempts"] == 2
        finally:
            await client.stop()
            await healthy_worker.stop()

    asyncio.run(scenario())


def test_remote_task_timeout_and_cancellation():
    async def scenario():
        client = MeshNode(port=0, node_id="client")
        worker = MeshNode(port=0, node_id="worker")

        def slow_sync(duration):
            time.sleep(duration)
            return "done"

        async def slow_async(duration):
            await asyncio.sleep(duration)
            return "done"

        worker.register_task("slow_sync", slow_sync)
        worker.register_task("slow_async", slow_async)

        try:
            await worker.start()
            await client.start()
            await client.join_network("127.0.0.1", worker.port, "worker")
            client.scheduler.update_peer_load("worker", 10, 10)

            with pytest.raises(asyncio.TimeoutError):
                await client.submit_task("slow_sync", [1.5], timeout=0.15)
            assert client.list_tasks()[0]["status"] == "timed_out"

            # Now test explicit cancellation of a running remote task
            bg = asyncio.create_task(client.submit_task("slow_async", [5.0], timeout=10))
            await asyncio.sleep(0.08)
            active = client.list_tasks(status="running")
            assert len(active) == 1
            cancelled = await client.cancel_task(active[0]["task_id"])
            assert cancelled is True
            with pytest.raises(asyncio.CancelledError):
                await bg
            assert client.get_task(active[0]["task_id"])["status"] == "cancelled"
        finally:
            await client.stop()
            await worker.stop()

    asyncio.run(scenario())


def test_idempotency_key_prevents_duplicate_execution():
    async def scenario():
        client = MeshNode(port=0, node_id="client")
        worker = MeshNode(port=0, node_id="worker")
        counter = {"calls": 0}

        def counted_square(x):
            counter["calls"] += 1
            return x * x

        worker.register_task("counted_square", counted_square)
        try:
            await worker.start()
            await client.start()
            await client.join_network("127.0.0.1", worker.port, "worker")
            client.scheduler.update_peer_load("worker", 10, 10)

            r1 = await client.submit_task(
                "counted_square",
                [7],
                priority=TaskPriority.HIGH,
                idempotency_key="job-123",
            )
            r2 = await client.submit_task(
                "counted_square",
                [7],
                priority=TaskPriority.HIGH,
                idempotency_key="job-123",
            )
            assert r1 == 49
            assert r2 == 49
            assert counter["calls"] == 1
        finally:
            await client.stop()
            await worker.stop()

    asyncio.run(scenario())
