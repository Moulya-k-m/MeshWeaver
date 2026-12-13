
import asyncio
import tempfile
import unittest
import uuid

from pathlib import Path
from unittest.mock import patch

import day5_wk1.node as node_module
from day5_wk1.node import SEED_PORTS, Node


async def wait_until(condition, timeout=15):
    deadline = asyncio.get_running_loop().time() + timeout

    while asyncio.get_running_loop().time() < deadline:
        if condition():
            return True
        await asyncio.sleep(0.2)

    return False


class TestLiveTaskRecovery(unittest.IsolatedAsyncioTestCase):

    async def test_forwarded_task_recovers_after_peer_failure(self):

        with tempfile.TemporaryDirectory() as temp_dir:

            ports = [18301, 18302, 18303]

            nodes = [
                Node(
                    uuid.uuid4().hex,
                    port,
                    journal_path=str(
                        Path(temp_dir) / f"node_{port}.jsonl"
                    ),
                )
                for port in ports
            ]

            origin = nodes[0]
            failed_peer = nodes[1]
            failed_id = failed_peer.node_id

            for node in nodes:
                node.table.suspect_after = 2.0
                node.table.dead_after = 4.0

            original_worker = node_module.worker_loop

            async def controlled_worker(store, node_id):
                if node_id == failed_id:
                    await asyncio.Event().wait()
                else:
                    await original_worker(store, node_id)

            tasks = []

            try:
                with patch.object(
                    node_module,
                    "SEED_PORTS",
                    [node.udp_port for node in nodes],
                    ), patch.object(
                         node_module,
                    "worker_loop",
                    controlled_worker,
                ):

                    tasks = [
                        asyncio.create_task(node.run())
                        for node in nodes
                    ]

                    discovered = await wait_until(
                        lambda: all(
                            len(node.table.alive_peers()) == 2
                            for node in nodes
                        ),
                        timeout=12,
                    )

                    self.assertTrue(
                        discovered,
                        "Three nodes should discover each other",
                    )

                    gossiped = await wait_until(
                        lambda: all(
                            failed_id in node.scheduler.load_reports
                            for node in [origin]
                        ),
                        timeout=12,
                    )

                    self.assertTrue(
                        gossiped,
                        "Origin should receive peer load reports",
                    )

                    # Deterministically direct the task to Node B.
                    origin.scheduler.choose_peer = (
                        lambda exclude=None: {
                            "node_id": failed_id,
                            "host": "127.0.0.1",
                            "tcp_port": failed_peer.tcp_port,
                            "load_score": 0,
                        }
                    )

                    response = await origin.request_peer(
                        "127.0.0.1",
                        origin.tcp_port,
                        {
                            "type": "SUBMIT_TASK",
                            "payload": {
                                "operation": "ADD",
                                "a": 19,
                                "b": 23,
                            },
                        },
                    )

                    self.assertEqual(
                        response["type"],
                        "TASK_ACCEPTED",
                    )
                    self.assertTrue(response["forwarded"])

                    task_id = response["task_id"]

                    self.assertIn(task_id, origin.remote_tasks)
                    self.assertIsNotNone(
                        failed_peer.store.get(task_id)
                    )

                    print("PASS: Task forwarded to Node B")

                    # Stop Node B while its worker is held.
                    tasks[1].cancel()

                    await asyncio.gather(
                        tasks[1],
                        return_exceptions=True,
                    )

                    print("PASS: Node B stopped")

                    detected = await wait_until(
                        lambda: (
                            failed_id in origin.table.peers
                            and origin.table.peers[failed_id].state
                            == "DEAD"
                        ),
                        timeout=10,
                    )

                    self.assertTrue(
                        detected,
                        "Node A should detect Node B as DEAD",
                    )

                    print("PASS: Node A detected Node B failure")

                    recovered = await wait_until(
                        lambda: (
                            origin.store.get(task_id) is not None
                            and origin.store.get(task_id).status
                            == "COMPLETED"
                        ),
                        timeout=12,
                    )

                    self.assertTrue(
                        recovered,
                        "Origin should recover and execute the task",
                    )

                    task = origin.store.get(task_id)

                    self.assertEqual(
                        task.result,
                        {"ok": True, "value": 42},
                    )

                    self.assertNotIn(
                        task_id,
                        origin.remote_tasks,
                    )

                    print("PASS: Forwarded task recovered")
                    print("PASS: Recovered task executed successfully")
                    print("PASS: Result = 42")

            finally:
                for task in tasks:
                    if not task.done():
                        task.cancel()

                await asyncio.gather(
                    *tasks,
                    return_exceptions=True,
                )


if __name__ == "__main__":
    unittest.main()
