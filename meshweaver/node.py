
import asyncio

from meshweaver.protocol import (
    create_message,
    encode_message,
    decode_message
)
from meshweaver.identity import NodeIdentity
from meshweaver.peer import Peer, PeerRegistry
from meshweaver.dht import DHT
from meshweaver.resources import ResourceMonitor
from meshweaver.scheduler import Scheduler
from meshweaver.tasks import TaskManager


def execute_task(payload, registered_functions=None):
    """Execute a built-in operation or an explicitly registered function."""
    if not isinstance(payload, dict):
        raise TypeError("Task payload must be a dictionary")

    operation = payload.get("operation")
    args = payload.get("args", [])

    if not isinstance(args, (list, tuple)):
        raise TypeError("Task args must be a list or tuple")

    if registered_functions and operation in registered_functions:
        return registered_functions[operation](*args)

    if operation == "add":
        return sum(args)

    elif operation == "multiply":
        result = 1
        for number in args:
            result *= number
        return result

    elif operation == "divide":
        if len(args) < 2:
            raise ValueError("Division requires at least two numbers")

        result = args[0]

        for number in args[1:]:
            if number == 0:
                raise ZeroDivisionError("Cannot divide by zero")
            result /= number

        return result

    raise ValueError(f"Unsupported operation: {operation}")


class MeshNode:
    """Represents a MeshWeaver node."""

    RESOURCE_UPDATE_INTERVAL = 5
    REQUEST_TIMEOUT = 5
    HEARTBEAT_INTERVAL = 3
    HEARTBEAT_FAILURE_THRESHOLD = 3

    def __init__(self, host="127.0.0.1", port=8888, node_id=None):
        self.host = host
        self.port = port

        self.identity = NodeIdentity(node_id)
        self.peer_registry = PeerRegistry()
        self.server = None

        # Distributed discovery and storage.
        self.dht = DHT(self)

        # Resource monitoring and scheduling.
        self.resource_monitor = ResourceMonitor()
        self.scheduler = Scheduler()
        self.tasks = TaskManager()
        self.task_functions = {}

        # Background tasks.
        self._resource_task = None
        self._heartbeat_task = None
        self._heartbeat_failures = {}

    def register_task(self, name, function):
        """Register a trusted local function by name."""
        if not isinstance(name, str) or not name.isidentifier():
            raise ValueError("Task name must be a valid Python identifier")

        if not callable(function):
            raise TypeError("Task function must be callable")

        if name in {"add", "multiply", "divide"}:
            raise ValueError("Built-in task names cannot be overridden")

        self.task_functions[name] = function

    async def submit_task(self, operation, args=None, timeout=30, retries=3):
        """Submit a task to a peer or execute locally if none are available."""
        args = [] if args is None else args

        if not isinstance(args, (list, tuple)):
            raise TypeError("args must be a list or tuple")

        record = await self.tasks.create(operation)

        payload = {
            "operation": operation,
            "args": list(args),
            "task_id": record.task_id
        }

        try:
            await self.tasks.transition(record.task_id, "scheduled")
            await self.tasks.transition(record.task_id, "running")

            try:
                result = await asyncio.wait_for(
                    self.route_task(payload, retries=retries),
                    timeout=timeout
                )

            except RuntimeError as exc:
                if str(exc) != "No available peers for task execution":
                    raise

                # Execute locally only if no peers are available.
                await self.tasks.set_executor(
                    record.task_id,
                    self.get_node_id()
                )

                result = await asyncio.wait_for(
                    asyncio.to_thread(
                        execute_task,
                        payload,
                        self.task_functions
                    ),
                    timeout=timeout
                )

            await self.tasks.transition(
                record.task_id,
                "completed",
                result=result
            )

            return result

        except asyncio.TimeoutError:
            await self.tasks.transition(
                record.task_id,
                "timed_out",
                error="Task timed out"
            )
            raise

        except Exception as exc:
            await self.tasks.transition(
                record.task_id,
                "failed",
                error=str(exc)
            )
            raise

    def get_task(self, task_id):
        return self.tasks.get(task_id)

    def list_tasks(self):
        return self.tasks.list()

    def get_status(self):
        """Return a JSON-compatible node status snapshot."""
        return {
            "node_id": self.get_node_id(),
            "host": self.host,
            "port": self.port,
            "running": self.server is not None,
            "peer_count": len(self.get_peers()),
            "resources": self.resource_monitor.get_resource_usage(),
            "tasks": self.list_tasks()
        }

    def get_node_id(self):
        return self.identity.get_id()

    def add_peer(self, peer):
        if peer.node_id == self.get_node_id():
            raise ValueError("A node cannot register itself as a peer")

        self.peer_registry.add_peer(peer)

    def get_peers(self):
        return self.peer_registry.get_all_peers()

    async def _send_message(self, peer, message_type, payload):
        """Send one message to a peer and return its response."""
        reader = None
        writer = None

        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(peer.host, peer.port),
                timeout=self.REQUEST_TIMEOUT
            )

            message = create_message(
                message_type,
                self.get_node_id(),
                payload
            )

            writer.write(encode_message(message).encode())
            await writer.drain()

            response_data = await asyncio.wait_for(
                reader.readline(),
                timeout=self.REQUEST_TIMEOUT
            )

            if not response_data:
                raise ConnectionError("Peer closed the connection")

            return decode_message(response_data.decode().strip())

        finally:
            if writer is not None:
                writer.close()

                try:
                    await writer.wait_closed()
                except OSError:
                    pass

    async def broadcast_resource_update(self):
        """Send this node's resource usage to known peers."""
        usage = self.resource_monitor.get_resource_usage()

        payload = {
            "host": self.host,
            "port": self.port,
            "cpu_percent": usage["cpu_percent"],
            "memory_percent": usage["memory_percent"]
        }

        for peer in self.get_peers():
            try:
                await self._send_message(
                    peer,
                    "resource_update",
                    payload
                )
            except (OSError, asyncio.TimeoutError, ConnectionError) as error:
                print(
                    f"Resource update to {peer.node_id} failed: {error}"
                )

    async def _resource_update_loop(self):
        """Periodically share resource usage."""
        while True:
            try:
                await self.broadcast_resource_update()
            except Exception as error:
                print(f"Resource monitoring error: {error}")

            await asyncio.sleep(self.RESOURCE_UPDATE_INTERVAL)

    async def _heartbeat_loop(self):
        """Monitor peer availability."""
        while True:
            for peer in self.get_peers():
                peer_id = peer.node_id

                if peer_id not in self.scheduler.peer_loads:
                    self.scheduler.update_peer_load(
                        peer_id,
                        cpu_percent=100,
                        memory_percent=100
                    )

                alive = await self.dht.ping_peer(peer)

                if alive:
                    self._heartbeat_failures[peer_id] = 0
                    self.scheduler.set_peer_availability(peer_id, True)

                else:
                    failures = self._heartbeat_failures.get(peer_id, 0) + 1
                    self._heartbeat_failures[peer_id] = failures

                    if failures >= self.HEARTBEAT_FAILURE_THRESHOLD:
                        self.scheduler.set_peer_availability(
                            peer_id,
                            False
                        )

            await asyncio.sleep(self.HEARTBEAT_INTERVAL)

    async def route_task(self, payload, retries=3):
        """Route a task to the least-loaded available peer."""
        if not isinstance(payload, dict):
            raise TypeError("Task payload must be a dictionary")

        if isinstance(retries, bool) or not isinstance(retries, int):
            raise ValueError("Retries must be a positive integer")

        if retries < 1:
            raise ValueError("Retries must be a positive integer")

        attempted_peers = set()

        while len(attempted_peers) < retries:
            try:
                peer_id = self.scheduler.select_peer()
            except RuntimeError:
                raise RuntimeError(
                    "No available peers for task execution"
                )

            if peer_id in attempted_peers:
                self.scheduler.set_peer_availability(peer_id, False)
                continue

            attempted_peers.add(peer_id)
            peer = self.peer_registry.get_peer(peer_id)

            if peer is None:
                self.scheduler.set_peer_availability(peer_id, False)
                continue

            try:
                response = await self._send_message(
                    peer,
                    "task",
                    payload
                )

                if response.get("type") != "result":
                    raise ConnectionError(
                        "Peer returned an unexpected response"
                    )

                result_payload = response.get("payload", {})

                if result_payload.get("status") == "success":
                    self.scheduler.set_peer_availability(peer_id, True)

                    # Record which peer executed the task.
                    task_id = payload.get("task_id")

                    if task_id and self.tasks.get(task_id):
                        await self.tasks.set_executor(task_id, peer_id)

                    return result_payload.get("result")

                if result_payload.get("status") == "error":
                    raise RuntimeError(
                        "Remote task failed: "
                        f"{result_payload.get('error', 'Unknown error')}"
                    )

                raise ConnectionError("Invalid task response")

            except RuntimeError:
                raise

            except (OSError, asyncio.TimeoutError, ConnectionError) as error:
                print(f"Peer {peer_id} failed: {error}")
                self.scheduler.set_peer_availability(peer_id, False)

        raise RuntimeError(
            "Task could not be routed: all attempted peers are unavailable"
        )

    async def handle_client(self, reader, writer):
        """Handle incoming TCP messages."""
        address = writer.get_extra_info("peername")
        print(f"Node {self.get_node_id()} connected to {address}")

        try:
            while True:
                data = await reader.readline()

                if not data:
                    break

                try:
                    message = decode_message(data.decode().strip())

                    print(
                        f"Received from {message['sender']}: "
                        f"{message['payload']}"
                    )

                    if message["type"] == "task":
                        payload = message["payload"]
                        task_id = payload.get("task_id")
                        operation = payload.get("operation")

                        try:
                            # Create a worker-side task record.
                            record = await self.tasks.create(
                                operation,
                                task_id=task_id
                            )

                            task_id = record.task_id

                            await self.tasks.transition(
                                task_id,
                                "scheduled"
                            )

                            await self.tasks.transition(
                                task_id,
                                "running",
                                executor=self.get_node_id()
                            )

                            result = await asyncio.to_thread(
                                execute_task,
                                payload,
                                self.task_functions
                            )

                            await self.tasks.transition(
                                task_id,
                                "completed",
                                result=result
                            )

                            response = create_message(
                                "result",
                                self.get_node_id(),
                                {
                                    "status": "success",
                                    "result": result,
                                    "executor": self.get_node_id(),
                                    "task_id": task_id
                                }
                            )

                        except Exception as error:
                            current = (
                                self.tasks.get(task_id)
                                if task_id else None
                            )

                            if current and current["status"] in {
                                "pending", "scheduled", "running"
                            }:
                                await self.tasks.transition(
                                    task_id,
                                    "failed",
                                    error=str(error),
                                    executor=self.get_node_id()
                                )

                            response = create_message(
                                "result",
                                self.get_node_id(),
                                {
                                    "status": "error",
                                    "error": str(error),
                                    "executor": self.get_node_id(),
                                    "task_id": task_id
                                }
                            )

                    elif message["type"] == "resource_update":
                        sender_id = message["sender"]
                        payload = message["payload"]

                        if sender_id != self.get_node_id():
                            host = payload.get("host")
                            port = payload.get("port")

                            # Register unknown peers.
                            if self.peer_registry.get_peer(sender_id) is None:
                                try:
                                    self.add_peer(
                                        Peer(
                                            node_id=sender_id,
                                            host=host,
                                            port=port
                                        )
                                    )
                                except (TypeError, ValueError):
                                    pass

                            self.scheduler.update_peer_load(
                                sender_id,
                                payload["cpu_percent"],
                                payload["memory_percent"]
                            )

                        response = create_message(
                            "ack",
                            self.get_node_id(),
                            {"status": "resource_update_received"}
                        )

                    elif message["type"] in {
                        "ping",
                        "find_node",
                        "store",
                        "find_value"
                    }:
                        response = await self.dht.handle_message(message)

                    else:
                        response = create_message(
                            "ack",
                            self.get_node_id(),
                            f"Message received: {message['payload']}"
                        )

                    writer.write(encode_message(response).encode())
                    await writer.drain()

                except Exception as error:
                    print(f"Error processing message: {error}")

        finally:
            writer.close()

            try:
                await writer.wait_closed()
            except OSError:
                pass

            print(f"Disconnected: {address}")

    async def start(self):
        """Start the TCP server and background tasks."""
        if self.server is not None:
            raise RuntimeError("Node server is already running")

        self.server = await asyncio.start_server(
            self.handle_client,
            self.host,
            self.port
        )

        print(
            f"MeshWeaver node {self.get_node_id()} "
            f"running at {self.host}:{self.port}"
        )

        self._resource_task = asyncio.create_task(
            self._resource_update_loop()
        )

        self._heartbeat_task = asyncio.create_task(
            self._heartbeat_loop()
        )

    async def join_network(
        self,
        bootstrap_host,
        bootstrap_port,
        bootstrap_node_id
    ):
        """Join an existing MeshWeaver network."""
        bootstrap_peer = Peer(
            node_id=bootstrap_node_id,
            host=bootstrap_host,
            port=bootstrap_port
        )

        return await self.dht.join(bootstrap_peer)

    async def stop(self):
        """Stop the node and its background tasks."""
        if self._resource_task is not None:
            self._resource_task.cancel()

            try:
                await self._resource_task
            except asyncio.CancelledError:
                pass

            self._resource_task = None

        if self._heartbeat_task is not None:
            self._heartbeat_task.cancel()

            try:
                await self._heartbeat_task
            except asyncio.CancelledError:
                pass

            self._heartbeat_task = None

        if self.server is not None:
            self.server.close()
            await self.server.wait_closed()
            self.server = None

            print(f"Node {self.get_node_id()} stopped")

    async def serve_forever(self):
        """Keep the node running."""
        if self.server is None:
            await self.start()

        async with self.server:
            await self.server.serve_forever()


async def main():
    node = MeshNode()

    try:
        await node.serve_forever()

    except KeyboardInterrupt:
        print("Shutting down MeshWeaver node...")

    finally:
        await node.stop()


if __name__ == "__main__":
    asyncio.run(main())


async def handle_client(reader, writer):
    """Backward-compatible standalone client handler."""
    address = writer.get_extra_info("peername")
    print(f"Connected to {address}")

    try:
        while True:
            data = await reader.readline()

            if not data:
                break

            try:
                message = decode_message(data.decode().strip())

                if message["type"] == "task":
                    try:
                        result = execute_task(message["payload"])

                        response = create_message(
                            "result",
                            "MeshWeaver",
                            {
                                "status": "success",
                                "result": result
                            }
                        )

                    except Exception as error:
                        response = create_message(
                            "result",
                            "MeshWeaver",
                            {
                                "status": "error",
                                "error": str(error)
                            }
                        )

                else:
                    response = create_message(
                        "ack",
                        "MeshWeaver",
                        f"Message received: {message['payload']}"
                    )

                writer.write(encode_message(response).encode())
                await writer.drain()

            except Exception as error:
                print(f"Error processing message: {error}")

    finally:
        writer.close()

        try:
            await writer.wait_closed()
        except OSError:
            pass
