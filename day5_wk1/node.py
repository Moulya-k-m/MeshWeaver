
import argparse
import asyncio
import logging
import os
import sys
import time
import uuid
from pathlib import Path

# Support both repository execution and installed-package execution.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from discovery import Discovery
from framing import read_msg, write_msg
from peer_table import PeerTable
from resource_gossip import ResourceGossip, send_load_report
from resource_monitor import snapshot, load_score
from scheduler import Scheduler
from task_store import TaskStore
from worker import worker_loop
from security import sign, verify

# Project root and Day 29 duplicate guard.
sys.path.insert(
    0,
    str(Path(__file__).resolve().parent.parent)
)

from day28_wk5.node_recovery import NodeFailureRecovery
from day29_wk5.duplicate_guard import DuplicateExecutionGuard
from day32_wk6.replay_protection import ReplayProtection

# Import the Week 3 routing logger.
sys.path.insert(
    0,
    str(Path(__file__).resolve().parent.parent / "day15_wk3")
)

from routing_logger import RoutingDecisionLogger


SEED_PORTS = [50001, 50002, 50003]


class Node:

    def __init__(self, node_id, tcp_port, journal_path=None):

        self.node_id = node_id
        self.tcp_port = tcp_port
        self.udp_port = 50000 + tcp_port % 1000

        self.started = time.monotonic()

        self.table = PeerTable()

        data_dir = Path(os.environ.get(
            "MESHWEAVER_DATA_DIR",
            Path.home() / ".meshweaver"
        ))
        data_dir.mkdir(parents=True, exist_ok=True)

        if journal_path is None:
            journal_path = data_dir / f"node_{tcp_port}_tasks.jsonl"

        self.store = TaskStore(
            node_id,
            journal_path=journal_path
        )

        # Day 28: Recover tasks assigned to failed peers.
        self.recovery = NodeFailureRecovery(self.store)

        # Track remotely forwarded tasks and retain their payloads
        # for recovery if the destination peer fails.
        self.remote_tasks = {}

        # Day 29: Duplicate request protection.
        duplicate_journal_path = (
            data_dir / f"node_{tcp_port}_duplicate_requests.jsonl"
        )

        self.duplicate_guard = DuplicateExecutionGuard(
            duplicate_journal_path
        )

        # Day 32: Network message replay protection.
        replay_journal_path = (
            data_dir / f"node_{tcp_port}_replay.jsonl"
        )

        self.replay_protection = ReplayProtection(
            ttl=10.0,
            max_entries=10000,
            journal_path=replay_journal_path
        )

        # Week 3: Initialize routing decision logger.
        routing_log_dir = data_dir / "routing_logs"
        routing_log_dir.mkdir(parents=True, exist_ok=True)

        self.routing_logger = RoutingDecisionLogger(
            routing_log_dir / f"node_{tcp_port}.jsonl"
        )

        self.scheduler = Scheduler(self.table)

        self.gossip = ResourceGossip(
            node_id=node_id,
            peer_table=self.table,
            scheduler=self.scheduler,
            snapshot_function=lambda: snapshot(
                self.store.active_count()
            ),
            interval=5.0,
        )

        self.discovery = Discovery(
            node_id,
            tcp_port,
            self.table,
            self.on_peer_event,
            self.udp_port,
        )

    def on_peer_event(self, event, peer_id):

        logging.info(
            "Peer event: %s - %s",
            event,
            peer_id[:8],
        )

    def current_load(self):
        return snapshot(self.store.active_count())

    async def request_peer(self, host, port, message):

        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port),
            timeout=3.0,
        )

        try:
            signed_message = sign(message)

            await write_msg(writer, signed_message)

            response = await asyncio.wait_for(
                read_msg(reader),
                timeout=3.0,
            )

            if not verify(response):
                raise ConnectionError(
                    "Peer response failed HMAC verification"
                )

            return response

        finally:
            writer.close()
            await writer.wait_closed()

    # Day 29: Duplicate request protection.
    async def handle_request(self, req):

        kind = req.get("type") if isinstance(req, dict) else None
        request_id = req.get("request_id") if isinstance(req, dict) else None

        # Use the existing task ID for forwarded tasks
        # when no request ID is supplied.
        if kind == "FORWARD_TASK" and not request_id:
            request_id = req.get("task_id")

        # Preserve normal handling for requests without an ID.
        if not request_id:
            return await self._handle_request(req)

        key = f"{kind}:{request_id}"

        return await self.duplicate_guard.execute(
            key,
            lambda: self._handle_request(req)
        )

    async def _handle_request(self, req):

        kind = req.get("type") if isinstance(req, dict) else None

        if kind == "PEERS":

            return {
                "type": "PEERS_RESPONSE",
                "peers": [
                    vars(peer)
                    for peer in self.table.peers.values()
                ],
            }

        if kind == "STATUS":

            return {
                "type": "STATUS_RESPONSE",
                "node_id": self.node_id,
                "uptime_seconds": round(
                    time.monotonic() - self.started, 2
                ),
                "load": self.current_load(),
                "queue": self.store.stats(),
                "peer_count": len(self.table.peers),
            }

        if kind == "LOAD_REPORT":

            sender = req.get("node_id")
            peer = self.table.peers.get(sender)

            if peer is None or peer.state != "ALIVE":
                return {
                    "type": "LOAD_REJECTED",
                    "reason": "Unknown or inactive peer",
                }

            accepted = self.gossip.receive_report(req)

            if accepted:
                logging.info(
                    "Received resource report from peer %s",
                    sender[:8],
                )

            return {
                "type": "LOAD_REPORT_ACK" if accepted
                else "LOAD_REJECTED"
            }

        if kind == "SUBMIT_TASK":

            payload = req.get("payload")

            if not isinstance(payload, dict):
                return {
                    "type": "ERROR",
                    "reason": "Payload must be a dictionary",
                }

            local_score = load_score(self.current_load())

            peer = self.scheduler.choose_peer(
                exclude=self.node_id
            )

            logging.info(
                "LOCAL LOAD SCORE: %.2f",
                local_score
            )

            if peer:
                logging.info(
                    "PEER LOAD SCORE: %.2f | PEER: %s",
                    peer["load_score"],
                    peer["node_id"][:8]
                )
            else:
                logging.info("NO ELIGIBLE PEER FOUND")

            # Attempt remote forwarding when peer is less loaded.
            if peer and peer["load_score"] < local_score:

                task_id = uuid.uuid4().hex[:8]

                try:
                    logging.info(
                        "Attempting to forward task %s to peer %s",
                        task_id,
                        peer["node_id"][:8],
                    )

                    response = await self.request_peer(
                        peer["host"],
                        peer["tcp_port"],
                        {
                            "type": "FORWARD_TASK",
                            "task_id": task_id,
                            "request_id": req.get("request_id"),
                            "payload": payload,
                            "origin": self.node_id,
                            "hops": 1,
                        },
                    )

                    if response.get("type") == "TASK_ACCEPTED":

                        self.remote_tasks[task_id] = {
                            "host": peer["host"],
                            "tcp_port": peer["tcp_port"],
                            "node_id": peer["node_id"],
                            "payload": payload,
                        }

                        self.routing_logger.record(
                            task_id=task_id,
                            node_id=self.node_id,
                            decision="FORWARDED",
                            reason="Peer had a lower load score",
                            local_score=local_score,
                            peer=peer,
                        )

                        logging.info(
                            "Task %s successfully forwarded to peer %s",
                            task_id,
                            peer["node_id"][:8],
                        )

                        return {
                            "type": "TASK_ACCEPTED",
                            "task_id": task_id,
                            "node_id": peer["node_id"],
                            "forwarded": True,
                        }

                    logging.warning(
                        "Peer rejected forwarded task: %s",
                        response,
                    )

                    fallback_reason = "Peer rejected forwarded task"

                except (
                    ConnectionError,
                    OSError,
                    asyncio.TimeoutError
                ):

                    logging.warning(
                        "Could not forward task to peer %s",
                        peer["node_id"][:8],
                    )

                    fallback_reason = "Peer forwarding failed"

            elif peer:

                fallback_reason = (
                    "Local node had an equal or lower load score"
                )

            else:

                fallback_reason = (
                    "No eligible peer with a fresh load report"
                )

            # Fall back to local task execution.
            logging.info(
                "Executing task locally on node %s",
                self.node_id[:8],
            )

            task_id = await self.store.add(
                payload,
                origin=self.node_id,
            )

            self.routing_logger.record(
                task_id=task_id,
                node_id=self.node_id,
                decision="LOCAL",
                reason=fallback_reason,
                local_score=local_score,
                peer=peer,
            )

            return {
                "type": "TASK_ACCEPTED",
                "task_id": task_id,
                "node_id": self.node_id,
                "forwarded": False,
            }

        if kind == "FORWARD_TASK":

            payload = req.get("payload")
            task_id = req.get("task_id")
            hops = req.get("hops", 1)

            if (
                not isinstance(payload, dict)
                or not isinstance(task_id, str)
                or not isinstance(hops, int)
                or isinstance(hops, bool)
                or hops < 0
                or hops > 1
            ):

                return {
                    "type": "ERROR",
                    "reason": "Invalid forwarded task",
                }

            await self.store.add(
                payload,
                task_id=task_id,
                hops=hops,
                origin=req.get("origin"),
            )

            logging.info(
                "Accepted forwarded task %s from node %s",
                task_id,
                str(req.get("origin", "unknown"))[:8],
            )

            return {
                "type": "TASK_ACCEPTED",
                "task_id": task_id,
                "node_id": self.node_id,
            }

        if kind == "GET_RESULT":

            task_id = req.get("task_id")

            remote = self.remote_tasks.get(task_id)

            if remote:

                try:
                    return await self.request_peer(
                        remote["host"],
                        remote["tcp_port"],
                        {
                            "type": "GET_RESULT",
                            "task_id": task_id,
                        },
                    )

                except (
                    ConnectionError,
                    OSError,
                    asyncio.TimeoutError
                ):

                    return {
                        "type": "RESULT_UNAVAILABLE",
                        "task_id": task_id,
                        "reason": "Remote node is unavailable",
                    }

            task = self.store.get(task_id)

            if task is None:

                return {
                    "type": "RESULT_NOT_FOUND",
                    "task_id": task_id,
                }

            return {
                "type": "RESULT_RESPONSE",
                "task_id": task.task_id,
                "status": task.status,
                "result": task.result,
                "error": task.error,
            }

        if kind == "HELLO":

            return {
                "type": "HELLO_ACK",
                "node_id": self.node_id,
            }

        return {
            "type": "ERROR",
            "reason": f"Unsupported request: {kind}",
        }

    async def handle_client(self, reader, writer):

        try:
            while True:

                req = await read_msg(reader)

                if not verify(req):
                    logging.warning(
                        "Rejected message with invalid HMAC signature"
                    )
                    break

                if not self.replay_protection.check_and_register(
                    req.get("message_id")
                ):
                    logging.warning(
                        "Rejected replayed message: %s",
                        req.get("message_id")
                    )
                    break

                response = await self.handle_request(req)

                await write_msg(
                    writer,
                    sign(response)
                )

        except asyncio.IncompleteReadError:
            pass

        except (ConnectionError, OSError):
            pass

        except Exception:
            logging.exception("Client request failed")

        finally:

            writer.close()

            try:
                await writer.wait_closed()
            except ConnectionError:
                pass

    async def reaper_loop(self):

        while True:

            changes = self.table.sweep()

            for node_id, old, new in changes:

                logging.info(
                    "Peer %s: %s -> %s",
                    node_id[:8],
                    old,
                    new,
                )

                if new == "DEAD":

                    self.gossip.remove_peer(node_id)

                    self.scheduler.load_reports.pop(
                        node_id, None
                    )

                    # Day 28: Recover tasks assigned to the dead node.
                    try:
                        recovered = await self.recovery.recover_node(
                            node_id
                        )

                        logging.warning(
                            "NODE FAILURE RECOVERY | "
                            "Node: %s | Tasks requeued: %d",
                            node_id[:8],
                            recovered,
                        )

                    except Exception:
                        logging.exception(
                            "Failed to recover tasks from node %s",
                            node_id[:8],
                        )

                    # Recover tasks originally forwarded to this peer.
                    for task_id, remote in list(
                        self.remote_tasks.items()
                    ):

                        if remote["node_id"] != node_id:
                            continue

                        try:
                            # Avoid inserting the same task twice.
                            if self.store.get(task_id) is None:
                                await self.store.add(
                                    remote["payload"],
                                    task_id=task_id,
                                    origin=self.node_id,
                                )

                            self.remote_tasks.pop(task_id, None)

                            logging.warning(
                                "REMOTE TASK RECOVERED | "
                                "Task: %s | Failed peer: %s",
                                task_id,
                                node_id[:8],
                            )

                        except Exception:
                            logging.exception(
                                "Failed to recover remote task %s",
                                task_id,
                            )

            await asyncio.sleep(1.0)

    async def run(self):

        loop = asyncio.get_running_loop()

        transport, _ = await loop.create_datagram_endpoint(
            lambda: self.discovery,
            local_addr=("127.0.0.1", self.udp_port),
        )

        server = None
        background_tasks = []

        try:

            server = await asyncio.start_server(
                self.handle_client,
                "127.0.0.1",
                self.tcp_port,
            )

            logging.info(
                "Node %s started | TCP: %d | UDP: %d | PID: %d",
                self.node_id[:8],
                self.tcp_port,
                self.udp_port,
                os.getpid(),
            )

            if self.store.recovered:
                logging.info(
                    "Recovered %d unfinished task(s) from disk",
                    self.store.recovered,
                )

            logging.info(
                "Total tasks currently in store: %d",
                len(self.store.tasks),
            )

            gossip_task = asyncio.create_task(
                self.gossip.gossip_loop(send_load_report)
            )

            discovery_task = asyncio.create_task(
                self.discovery.beacon_loop(
                    SEED_PORTS,
                    interval=0.5,
                )
            )

            reaper_task = asyncio.create_task(
                self.reaper_loop()
            )

            worker_task = asyncio.create_task(
                worker_loop(self.store, self.node_id)
            )

            background_tasks = [
                gossip_task,
                discovery_task,
                reaper_task,
                worker_task,
            ]

            async with server:
                await server.serve_forever()

        finally:

            for task in background_tasks:
                task.cancel()

            if background_tasks:
                await asyncio.gather(
                    *background_tasks,
                    return_exceptions=True,
                )

            if server is not None:
                server.close()
                await server.wait_closed()

            transport.close()

            self.store.close()

            logging.info(
                "Node %s stopped",
                self.node_id[:8],
            )


async def main():

    parser = argparse.ArgumentParser(
        description="MeshWeaver Day 5 Node"
    )

    parser.add_argument(
        "--tcp",
        type=int,
        required=True,
        help="TCP port: 8001, 8002 or 8003",
    )

    parser.add_argument(
        "--id",
        default=None,
        help="Optional node ID",
    )

    args = parser.parse_args()

    node_id = args.id or uuid.uuid4().hex

    node = Node(node_id, args.tcp)

    await node.run()


if __name__ == "__main__":

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        print("\nMeshWeaver node stopped.")
