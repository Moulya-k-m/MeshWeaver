"""Core MeshWeaver P2P node, task execution engine, and TCP server."""
import asyncio
from collections import OrderedDict, deque
import inspect
import logging
import time

from meshweaver.dht import DHT
from meshweaver.identity import NodeIdentity
from meshweaver.peer import Peer, PeerRegistry
from meshweaver.protocol import (
    create_message,
    decode_message,
    encode_message,
    read_bounded_line,
)
from meshweaver.resources import ResourceMonitor
from meshweaver.scheduler import Scheduler
from meshweaver.serialization import MAX_MESSAGE_BYTES
from meshweaver.tasks import RetryPolicy, TaskManager, TaskPriority

logger = logging.getLogger("meshweaver.node")

BUILTIN_OPERATIONS = frozenset({"add", "multiply", "divide"})


def execute_task(payload, registered_functions=None):
    """Execute a built-in operation or an explicitly registered function.

    Arbitrary Python source and pickled callables are intentionally unsupported.
    """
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

    if operation == "multiply":
        result = 1
        for number in args:
            result *= number
        return result

    if operation == "divide":
        if len(args) < 2:
            raise ValueError("Division requires at least two numbers")

        result = args[0]
        for number in args[1:]:
            if number == 0:
                raise ZeroDivisionError("Cannot divide by zero")
            result /= number
        return result

    raise ValueError(f"Unsupported operation: {operation}")


async def _run_task_callable(payload, registered_functions=None):
    """Execute a built-in or registered function without blocking the event loop."""
    if not isinstance(payload, dict):
        raise TypeError("Task payload must be a dictionary")
    operation = payload.get("operation")
    args = payload.get("args", [])
    if not isinstance(args, (list, tuple)):
        raise TypeError("Task args must be a list or tuple")

    if registered_functions and operation in registered_functions:
        fn = registered_functions[operation]
        if inspect.iscoroutinefunction(fn):
            return await fn(*args)
        return await asyncio.to_thread(fn, *args)

    return await asyncio.to_thread(execute_task, payload, None)


class MeshNode:
    """Represents an asynchronous P2P MeshWeaver worker/coordinator node."""

    RESOURCE_UPDATE_INTERVAL = 5
    REQUEST_TIMEOUT = 5
    HEARTBEAT_INTERVAL = 3
    HEARTBEAT_FAILURE_THRESHOLD = 3
    HEARTBEAT_EVICT_THRESHOLD = 10
    DHT_MAINTENANCE_INTERVAL = 30

    def __init__(
        self,
        host="127.0.0.1",
        port=8888,
        node_id=None,
        *,
        max_concurrent_tasks=8,
        capabilities=None,
        auth_token=None,
        max_connections=128,
        rate_limit_per_sec=200,
    ):
        if isinstance(max_concurrent_tasks, bool) or not isinstance(max_concurrent_tasks, int) or max_concurrent_tasks < 1:
            raise ValueError("max_concurrent_tasks must be a positive integer")
        if auth_token is not None and (not isinstance(auth_token, str) or not auth_token):
            raise ValueError("auth_token must be a non-empty string")

        self.host = host
        self.port = port

        self.identity = NodeIdentity(node_id)
        self.peer_registry = PeerRegistry()
        self.server = None

        self.max_concurrent_tasks = max_concurrent_tasks
        self.capabilities = sorted({str(c) for c in (capabilities or []) if str(c).strip()})
        self.auth_token = auth_token
        self.rate_limit_per_sec = rate_limit_per_sec

        # Distributed discovery and storage.
        self.dht = DHT(self)

        # Resource monitoring and least-load scheduling.
        self.resource_monitor = ResourceMonitor()
        self.scheduler = Scheduler()
        self.tasks = TaskManager()
        self.task_functions = {}

        # Concurrency, cancellation, idempotency, and connection management.
        self._local_semaphore = asyncio.Semaphore(max_concurrent_tasks)
        self._connection_semaphore = asyncio.Semaphore(max_connections)
        self._local_active_tasks = 0
        self._running_task_futures: dict[str, asyncio.Task] = {}
        self._active_client_tasks: set[asyncio.Task] = set()
        self._completed_remote_cache: OrderedDict[str, dict] = OrderedDict()
        self._rate_windows: dict[str, deque] = {}
        self._bootstrap_peers: list[Peer] = []

        # Background tasks.
        self._resource_task = None
        self._heartbeat_task = None
        self._dht_task = None
        self._heartbeat_failures = {}

    def register_task(self, name, function):
        """Register a trusted local function by name for remote invocation.

        Every node that may execute the function must register the same name.
        Do not register functions that perform unsafe or untrusted operations.
        """
        if not isinstance(name, str) or not name.isidentifier() or name.startswith("_"):
            raise ValueError("Task name must be a public valid Python identifier")
        if not callable(function):
            raise TypeError("Task function must be callable")
        if name in BUILTIN_OPERATIONS:
            raise ValueError("Built-in task names cannot be overridden")
        self.task_functions[name] = function

    def _local_resource_snapshot(self):
        usage = self.resource_monitor.get_resource_usage()
        return {
            "host": self.host,
            "port": self.port,
            "cpu_percent": usage["cpu_percent"],
            "memory_percent": usage["memory_percent"],
            "active_tasks": self._local_active_tasks,
            "max_concurrent_tasks": self.max_concurrent_tasks,
            "capabilities": list(self.capabilities),
            "registered_tasks": sorted(list(BUILTIN_OPERATIONS) + list(self.task_functions.keys())),
        }

    def _apply_peer_resource_snapshot(self, peer_id, payload, *, latency_ms=None):
        if peer_id == self.get_node_id() or not isinstance(payload, dict):
            return
        host = payload.get("host")
        port = payload.get("port")
        if host is not None and port is not None:
            if self.peer_registry.get_peer(peer_id) is None:
                try:
                    self.add_peer(Peer(node_id=peer_id, host=host, port=port))
                except (TypeError, ValueError):
                    return

        cpu = payload.get("cpu_percent")
        mem = payload.get("memory_percent")
        if cpu is None or mem is None:
            return
        active_tasks = payload.get("active_tasks", 0)
        max_tasks = payload.get("max_concurrent_tasks")
        capabilities = payload.get("capabilities")
        registered_tasks = payload.get("registered_tasks")

        try:
            self.scheduler.update_peer_load(
                peer_id,
                cpu,
                mem,
                active_tasks=active_tasks,
                max_concurrent_tasks=max_tasks,
                capabilities=capabilities,
                registered_tasks=registered_tasks,
                latency_ms=latency_ms,
            )
        except ValueError:
            return

        self.peer_registry.update_metadata(
            peer_id,
            cpu_percent=cpu,
            memory_percent=mem,
            active_tasks=active_tasks,
            max_concurrent_tasks=max_tasks,
            capabilities=capabilities,
            registered_tasks=registered_tasks,
        )

    async def submit_task(
        self,
        operation,
        args=None,
        timeout=30,
        retries=3,
        *,
        priority=TaskPriority.NORMAL,
        idempotency_key=None,
        required_capabilities=None,
        max_cpu_percent=100,
        max_memory_percent=100,
        retry_policy=None,
        strategy="least_cpu",
    ):
        """Submit a task to a schedulable peer, or execute locally if none are available."""
        args = [] if args is None else args
        if not isinstance(args, (list, tuple)):
            raise TypeError("args must be a list or tuple")
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
            raise ValueError("timeout must be a positive number")

        policy = retry_policy if retry_policy is not None else RetryPolicy(max_retries=retries)

        if idempotency_key is not None:
            existing = self.tasks.get_by_idempotency_key(idempotency_key)
            if existing is not None:
                if existing.status == "completed":
                    return existing.result
                if existing.status in {"pending", "scheduled", "running"}:
                    raise RuntimeError(f"Task with idempotency_key '{idempotency_key}' is already in progress")

        record = await self.tasks.create(
            operation,
            priority=int(priority),
            max_retries=policy.max_retries,
            idempotency_key=idempotency_key,
            required_capabilities=list(required_capabilities or []),
        )
        route_meta = {"executor": None, "attempts": 0, "diagnostics": None}

        async def _execute():
            payload = {
                "operation": operation,
                "args": list(args),
                "task_id": record.task_id,
                "timeout": float(timeout),
                "priority": int(priority),
            }
            if idempotency_key is not None:
                payload["idempotency_key"] = idempotency_key

            try:
                explanation = self.scheduler.explain_selection(
                    max_cpu_percent=max_cpu_percent,
                    max_memory_percent=max_memory_percent,
                    required_capabilities=required_capabilities,
                    strategy=strategy,
                )
                route_meta["diagnostics"] = explanation
                await self.tasks.transition(
                    record.task_id,
                    "scheduled",
                    executor=explanation.get("selected"),
                    execution_mode="remote" if explanation.get("selected") else "local",
                    diagnostics=explanation,
                )
                await self.tasks.transition(record.task_id, "running")
                return await self._route_task_with_meta(
                    payload,
                    policy=policy,
                    max_cpu_percent=max_cpu_percent,
                    max_memory_percent=max_memory_percent,
                    required_capabilities=required_capabilities,
                    strategy=strategy,
                    meta=route_meta,
                )
            except RuntimeError as exc:
                # Fall back locally only when no schedulable peers exist at all;
                # never mask failures from peers that were actually contacted.
                if str(exc) != "No available peers for task execution":
                    raise
                local_id = self.get_node_id()
                route_meta["executor"] = local_id
                route_meta["attempts"] = 1
                if record.status == "pending":
                    await self.tasks.transition(
                        record.task_id,
                        "scheduled",
                        executor=local_id,
                        execution_mode="local",
                    )
                    await self.tasks.transition(record.task_id, "running")
                else:
                    record.executor = local_id
                    record.execution_mode = "local"
                async with self._local_semaphore:
                    self._local_active_tasks += 1
                    try:
                        return await _run_task_callable(payload, self.task_functions)
                    finally:
                        self._local_active_tasks = max(0, self._local_active_tasks - 1)

        task_coro = asyncio.create_task(_execute())
        self._running_task_futures[record.task_id] = task_coro
        try:
            result = await asyncio.wait_for(task_coro, timeout=timeout)
            await self.tasks.transition(
                record.task_id,
                "completed",
                result=result,
                executor=route_meta["executor"] or record.executor or self.get_node_id(),
                attempts=route_meta["attempts"] or 1,
                diagnostics=route_meta["diagnostics"],
            )
            return result
        except asyncio.CancelledError:
            if record.status not in self.tasks.TERMINAL:
                await self.tasks.transition(
                    record.task_id,
                    "cancelled",
                    error="Task cancelled",
                    executor=route_meta["executor"] or record.executor,
                    attempts=route_meta["attempts"],
                )
            raise
        except asyncio.TimeoutError:
            if not task_coro.done():
                task_coro.cancel()
                try:
                    await task_coro
                except (asyncio.CancelledError, Exception):
                    pass
            if record.executor and record.executor != self.get_node_id():
                await self._send_cancel_to_peer(record.executor, record.task_id)
            if record.status not in self.tasks.TERMINAL:
                await self.tasks.transition(
                    record.task_id,
                    "timed_out",
                    error="Task timed out",
                    executor=route_meta["executor"] or record.executor,
                    attempts=route_meta["attempts"],
                )
            raise
        except Exception as exc:
            if record.status not in self.tasks.TERMINAL:
                await self.tasks.transition(
                    record.task_id,
                    "failed",
                    error=str(exc),
                    executor=route_meta["executor"] or record.executor,
                    attempts=route_meta["attempts"],
                    diagnostics=route_meta["diagnostics"],
                )
            raise
        finally:
            self._running_task_futures.pop(record.task_id, None)

    async def _send_cancel_to_peer(self, peer_id, task_id):
        peer = self.peer_registry.get_peer(peer_id)
        if peer is None:
            return False
        try:
            resp = await self._send_message(peer, "cancel_task", {"task_id": task_id})
            return resp.get("payload", {}).get("status") == "cancelled"
        except (OSError, asyncio.TimeoutError, ConnectionError, ValueError):
            return False

    async def cancel_task(self, task_id):
        """Cancel a pending, scheduled, or running task locally or on its remote executor."""
        record = self.tasks.tasks.get(task_id)
        if record is None:
            return False
        if record.status in self.tasks.TERMINAL:
            return False

        fut = self._running_task_futures.get(task_id)
        if fut is not None and not fut.done():
            fut.cancel()
            try:
                await fut
            except (asyncio.CancelledError, Exception):
                pass
            if record.executor and record.executor != self.get_node_id():
                await self._send_cancel_to_peer(record.executor, task_id)
            return True

        if record.executor and record.executor != self.get_node_id():
            await self._send_cancel_to_peer(record.executor, task_id)

        if record.status not in self.tasks.TERMINAL:
            await self.tasks.transition(task_id, "cancelled", error="Task cancelled")
        return True

    def get_task(self, task_id):
        return self.tasks.get(task_id)

    def list_tasks(self, status=None, limit=None):
        return self.tasks.list(status=status, limit=limit)

    def get_task_metrics(self):
        return self.tasks.get_metrics()

    def get_topology(self):
        """Return nodes and links for monitoring topology visualization."""
        local_id = self.get_node_id()
        local_usage = self.resource_monitor.get_resource_usage()
        nodes = [
            {
                "node_id": local_id,
                "role": "local",
                "host": self.host,
                "port": self.port,
                "status": "online" if self.server is not None else "stopped",
                "cpu_percent": local_usage["cpu_percent"],
                "memory_percent": local_usage["memory_percent"],
                "active_tasks": self._local_active_tasks,
                "max_concurrent_tasks": self.max_concurrent_tasks,
                "capabilities": list(self.capabilities),
            }
        ]
        edges = []
        for peer in self.get_peers():
            health = self.peer_registry.get_health(peer.node_id)
            load = self.scheduler.peer_loads.get(peer.node_id, {})
            nodes.append(
                {
                    "node_id": peer.node_id,
                    "role": "peer",
                    "host": peer.host,
                    "port": peer.port,
                    "status": health.status if health else "unknown",
                    "cpu_percent": load.get("cpu_percent"),
                    "memory_percent": load.get("memory_percent"),
                    "active_tasks": load.get("active_tasks", 0),
                    "max_concurrent_tasks": load.get("max_concurrent_tasks"),
                    "latency_ms": health.latency_ms if health else None,
                    "capabilities": list(load.get("capabilities") or []),
                }
            )
            edges.append(
                {
                    "source": local_id,
                    "target": peer.node_id,
                    "status": health.status if health else "unknown",
                    "latency_ms": health.latency_ms if health else None,
                }
            )
        return {"nodes": nodes, "edges": edges}

    def get_peers_detailed(self):
        """Return registered peers enriched with health, load, and capabilities."""
        items = []
        now = time.time()
        for peer in self.get_peers():
            health = self.peer_registry.get_health(peer.node_id)
            load = self.scheduler.peer_loads.get(peer.node_id, {})
            updated_at = load.get("updated_at")
            items.append(
                {
                    "node_id": peer.node_id,
                    "host": peer.host,
                    "port": peer.port,
                    "status": health.status if health else "unknown",
                    "available": load.get("available", False),
                    "cpu_percent": load.get("cpu_percent"),
                    "memory_percent": load.get("memory_percent"),
                    "active_tasks": load.get("active_tasks", 0),
                    "max_concurrent_tasks": load.get("max_concurrent_tasks"),
                    "latency_ms": health.latency_ms if health else None,
                    "consecutive_failures": health.consecutive_failures if health else 0,
                    "metric_age_s": round(now - updated_at, 2) if updated_at is not None else None,
                    "capabilities": sorted(load.get("capabilities") or ()),
                    "registered_tasks": sorted(load.get("registered_tasks") or ()),
                }
            )
        return items

    def get_status(self):
        """Return a JSON-compatible node status snapshot."""
        return {
            "node_id": self.get_node_id(),
            "host": self.host,
            "port": self.port,
            "running": self.server is not None,
            "peer_count": len(self.get_peers()),
            "online_peer_count": len(self.peer_registry.get_online_peers()),
            "active_tasks": self._local_active_tasks,
            "max_concurrent_tasks": self.max_concurrent_tasks,
            "capabilities": list(self.capabilities),
            "registered_tasks": sorted(list(BUILTIN_OPERATIONS) + list(self.task_functions.keys())),
            "resources": self.resource_monitor.get_detailed_metrics(),
            "task_metrics": self.get_task_metrics(),
            "dht": self.dht.get_stats(),
            "tasks": self.list_tasks(),
        }

    def get_node_id(self):
        return self.identity.get_id()

    def add_peer(self, peer):
        if peer.node_id == self.get_node_id():
            raise ValueError("A node cannot register itself as a peer")

        self.peer_registry.add_peer(peer)

    def get_peers(self):
        return self.peer_registry.get_all_peers()

    async def _send_message(self, peer, message_type, payload, timeout=None):
        """Send one message to a peer and return its response."""
        writer = None
        effective_timeout = self.REQUEST_TIMEOUT if timeout is None else timeout

        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(
                    peer.host,
                    peer.port,
                    limit=MAX_MESSAGE_BYTES + 1024,
                ),
                timeout=effective_timeout,
            )

            message = create_message(
                message_type,
                self.get_node_id(),
                payload,
                auth_token=self.auth_token,
            )

            writer.write(encode_message(message).encode("utf-8"))
            await asyncio.wait_for(writer.drain(), timeout=effective_timeout)

            response_data = await read_bounded_line(
                reader,
                max_bytes=MAX_MESSAGE_BYTES,
                timeout=effective_timeout,
            )

            if not response_data:
                raise ConnectionError("Peer closed the connection")

            return decode_message(
                response_data.decode("utf-8").strip(),
                auth_token=self.auth_token,
            )

        finally:
            if writer is not None:
                writer.close()

                try:
                    await writer.wait_closed()
                except (OSError, asyncio.CancelledError):
                    pass

    async def broadcast_resource_update(self):
        """Send this node's current resource usage to known peers and sync replies."""
        payload = self._local_resource_snapshot()

        for peer in self.get_peers():
            start = time.perf_counter()
            try:
                reply = await self._send_message(peer, "resource_update", payload)
                latency_ms = (time.perf_counter() - start) * 1000.0
                self.peer_registry.mark_seen(peer.node_id, latency_ms=latency_ms)
                ack_payload = reply.get("payload", {})
                if isinstance(ack_payload, dict) and "resource" in ack_payload:
                    self._apply_peer_resource_snapshot(
                        peer.node_id,
                        ack_payload["resource"],
                        latency_ms=latency_ms,
                    )
            except (OSError, asyncio.TimeoutError, ConnectionError, ValueError) as error:
                logger.debug("Resource update to %s failed: %s", peer.node_id, error)

    async def _resource_update_loop(self):
        """Periodically share resource usage with known peers."""
        while True:
            try:
                await self.broadcast_resource_update()
            except asyncio.CancelledError:
                raise
            except Exception as error:
                logger.warning("Resource monitoring error: %s", error)

            await asyncio.sleep(self.RESOURCE_UPDATE_INTERVAL)

    async def _heartbeat_loop(self):
        """Monitor peer availability, measure latency, and trigger reconnection."""
        while True:
            try:
                peers = self.get_peers()
                for peer in peers:
                    peer_id = peer.node_id
                    start = time.perf_counter()
                    alive = await self.dht.ping_peer(peer)
                    latency_ms = (time.perf_counter() - start) * 1000.0

                    if alive:
                        prev_failures = self._heartbeat_failures.get(peer_id, 0)
                        self._heartbeat_failures[peer_id] = 0
                        self.peer_registry.mark_seen(peer_id, latency_ms=latency_ms)
                        if peer_id in self.scheduler.peer_loads:
                            self.scheduler.set_peer_availability(peer_id, True)
                            self.scheduler.peer_loads[peer_id]["latency_ms"] = round(latency_ms, 3)

                        # Sync resource snapshot immediately if peer recovered or lacks fresh metrics.
                        load = self.scheduler.peer_loads.get(peer_id)
                        needs_sync = (
                            prev_failures > 0
                            or load is None
                            or (time.time() - load["updated_at"]) > (self.scheduler.metric_ttl * 0.5)
                        )
                        if needs_sync:
                            try:
                                reply = await self._send_message(
                                    peer,
                                    "resource_update",
                                    self._local_resource_snapshot(),
                                )
                                ack_payload = reply.get("payload", {})
                                if isinstance(ack_payload, dict) and "resource" in ack_payload:
                                    self._apply_peer_resource_snapshot(
                                        peer_id,
                                        ack_payload["resource"],
                                        latency_ms=latency_ms,
                                    )
                            except (OSError, asyncio.TimeoutError, ConnectionError, ValueError):
                                pass
                    else:
                        failures = self._heartbeat_failures.get(peer_id, 0) + 1
                        self._heartbeat_failures[peer_id] = failures
                        self.peer_registry.mark_failure(
                            peer_id,
                            offline_threshold=self.HEARTBEAT_FAILURE_THRESHOLD,
                        )

                        if failures >= self.HEARTBEAT_FAILURE_THRESHOLD:
                            if peer_id in self.scheduler.peer_loads:
                                self.scheduler.set_peer_availability(peer_id, False)
                        if failures >= self.HEARTBEAT_EVICT_THRESHOLD:
                            self.dht.routing_table.remove_peer(peer_id)

                # Attempt automatic bootstrap reconnection if all known peers are offline.
                if peers and not self.peer_registry.get_online_peers() and self._bootstrap_peers:
                    for bootstrap_peer in self._bootstrap_peers:
                        try:
                            await self.dht.join(bootstrap_peer)
                            await self.broadcast_resource_update()
                            break
                        except (OSError, asyncio.TimeoutError, ConnectionError, ValueError):
                            continue

                await asyncio.sleep(self.HEARTBEAT_INTERVAL)
            except asyncio.CancelledError:
                raise
            except Exception as error:
                logger.warning("Heartbeat loop error: %s", error)
                await asyncio.sleep(self.HEARTBEAT_INTERVAL)

    async def _dht_maintenance_loop(self):
        """Periodically expire stale DHT entries and refresh routing buckets."""
        while True:
            try:
                await asyncio.sleep(self.DHT_MAINTENANCE_INTERVAL)
                self.dht.cleanup_expired()
                await self.dht.refresh_stale_buckets()
                await self.dht.republish_local_values()
            except asyncio.CancelledError:
                raise
            except Exception as error:
                logger.warning("DHT maintenance error: %s", error)

    async def route_task(
        self,
        payload,
        retries=3,
        *,
        max_cpu_percent=100,
        max_memory_percent=100,
        required_capabilities=None,
        strategy="least_cpu",
        retry_policy=None,
    ):
        """Route a task to the least-loaded available peer."""
        return await self._route_task_with_meta(
            payload,
            retries=retries,
            max_cpu_percent=max_cpu_percent,
            max_memory_percent=max_memory_percent,
            required_capabilities=required_capabilities,
            strategy=strategy,
            policy=retry_policy,
            meta=None,
        )

    async def _route_task_with_meta(
        self,
        payload,
        *,
        retries=3,
        policy=None,
        max_cpu_percent=100,
        max_memory_percent=100,
        required_capabilities=None,
        strategy="least_cpu",
        meta=None,
    ):
        """Route a task with configurable retry policy, tracking executor and attempts."""
        if not isinstance(payload, dict):
            raise TypeError("Task payload must be a dictionary")

        if policy is None:
            if isinstance(retries, bool) or not isinstance(retries, int) or retries < 1:
                raise ValueError("Retries must be a positive integer")
            policy = RetryPolicy(max_retries=retries)

        attempted_peers = set()
        attempts = 0

        while attempts < policy.max_retries:
            try:
                peer_id = self.scheduler.select_peer(
                    max_cpu_percent=max_cpu_percent,
                    max_memory_percent=max_memory_percent,
                    required_capabilities=required_capabilities,
                    exclude_peers=attempted_peers,
                    strategy=strategy,
                )
            except RuntimeError:
                if not attempted_peers:
                    raise RuntimeError("No available peers for task execution")
                break

            attempted_peers.add(peer_id)
            attempts += 1
            if meta is not None:
                meta["attempts"] = attempts
                meta["executor"] = peer_id

            peer = self.peer_registry.get_peer(peer_id)
            if peer is None:
                self.scheduler.set_peer_availability(peer_id, False)
                continue

            self.scheduler.increment_active_tasks(peer_id)
            try:
                req_timeout = max(self.REQUEST_TIMEOUT, float(payload.get("timeout", self.REQUEST_TIMEOUT)))
                response = await self._send_message(peer, "task", payload, timeout=req_timeout)

                if response.get("type") == "error":
                    err = response.get("payload", {}).get("error", "Protocol error")
                    raise ConnectionError(err)

                if response.get("type") != "result":
                    raise ConnectionError("Peer returned an unexpected response")

                result_payload = response.get("payload", {})

                if result_payload.get("status") == "success":
                    self.scheduler.set_peer_availability(peer_id, True)
                    self.peer_registry.mark_seen(peer_id)
                    return result_payload.get("result")

                if result_payload.get("status") == "error":
                    raise RuntimeError(
                        f"Remote task failed: {result_payload.get('error', 'Unknown error')}"
                    )

                raise ConnectionError("Invalid task response")

            except RuntimeError:
                raise

            except asyncio.TimeoutError as error:
                logger.warning("Peer %s timed out on task: %s", peer_id, error)
                self.scheduler.set_peer_availability(peer_id, False)
                if not policy.retry_on_timeout and attempts >= policy.max_retries:
                    raise
                delay = policy.delay_for_attempt(attempts)
                if delay > 0:
                    await asyncio.sleep(delay)

            except (OSError, ConnectionError, ValueError) as error:
                logger.warning("Peer %s failed: %s", peer_id, error)
                self.scheduler.set_peer_availability(peer_id, False)
                self.peer_registry.mark_failure(
                    peer_id,
                    offline_threshold=self.HEARTBEAT_FAILURE_THRESHOLD,
                )
                delay = policy.delay_for_attempt(attempts)
                if delay > 0 and attempts < policy.max_retries:
                    await asyncio.sleep(delay)
            finally:
                self.scheduler.decrement_active_tasks(peer_id)

        raise RuntimeError("Task could not be routed: all attempted peers are unavailable")

    def _check_rate_limit(self, key: str) -> bool:
        if not self.rate_limit_per_sec or self.rate_limit_per_sec <= 0:
            return True
        now = time.monotonic()
        window = self._rate_windows.setdefault(key, deque())
        while window and now - window[0] > 1.0:
            window.popleft()
        if len(window) >= self.rate_limit_per_sec:
            return False
        window.append(now)
        return True

    async def _execute_remote_task_request(self, message):
        payload = message.get("payload")
        if not isinstance(payload, dict):
            return create_message(
                "result",
                self.get_node_id(),
                {"status": "error", "error": "Task payload must be a dictionary"},
                auth_token=self.auth_token,
            )

        operation = payload.get("operation")
        if not isinstance(operation, str) or not operation.strip():
            return create_message(
                "result",
                self.get_node_id(),
                {"status": "error", "error": "Task operation must be a non-empty string"},
                auth_token=self.auth_token,
            )

        task_id = payload.get("task_id")
        idem_key = payload.get("idempotency_key")
        cache_key = idem_key or task_id
        if isinstance(cache_key, str) and cache_key in self._completed_remote_cache:
            cached = self._completed_remote_cache[cache_key]
            self._completed_remote_cache.move_to_end(cache_key)
            return create_message("result", self.get_node_id(), cached, auth_token=self.auth_token)

        record_id = task_id if isinstance(task_id, str) and task_id.strip() else None
        try:
            record = await self.tasks.create(
                operation,
                task_id=record_id,
                priority=int(payload.get("priority", TaskPriority.NORMAL)),
                executor=self.get_node_id(),
                execution_mode="worker",
            )
        except ValueError:
            # Duplicate task_id in history: generate unique tracking id for this invocation
            record = await self.tasks.create(
                operation,
                executor=self.get_node_id(),
                execution_mode="worker",
            )

        task_timeout = payload.get("timeout")
        if task_timeout is not None and (
            isinstance(task_timeout, bool) or not isinstance(task_timeout, (int, float)) or task_timeout <= 0
        ):
            await self.tasks.transition(record.task_id, "failed", error="Invalid timeout")
            return create_message(
                "result",
                self.get_node_id(),
                {"status": "error", "error": "Invalid timeout"},
                auth_token=self.auth_token,
            )

        await self.tasks.transition(record.task_id, "scheduled", executor=self.get_node_id())
        await self.tasks.transition(record.task_id, "running")

        async def _run():
            async with self._local_semaphore:
                self._local_active_tasks += 1
                try:
                    return await _run_task_callable(payload, self.task_functions)
                finally:
                    self._local_active_tasks = max(0, self._local_active_tasks - 1)

        coro = asyncio.create_task(_run())
        self._running_task_futures[record.task_id] = coro

        try:
            result = await (
                asyncio.wait_for(coro, timeout=float(task_timeout))
                if task_timeout is not None
                else coro
            )
            await self.tasks.transition(record.task_id, "completed", result=result)
            res_payload = {"status": "success", "result": result, "task_id": record.task_id}
            if isinstance(cache_key, str):
                self._completed_remote_cache[cache_key] = res_payload
                while len(self._completed_remote_cache) > 1000:
                    self._completed_remote_cache.popitem(last=False)
            return create_message("result", self.get_node_id(), res_payload, auth_token=self.auth_token)

        except asyncio.CancelledError:
            if not coro.done():
                coro.cancel()
            if record.status not in self.tasks.TERMINAL:
                await self.tasks.transition(record.task_id, "cancelled", error="Task cancelled")
            return create_message(
                "result",
                self.get_node_id(),
                {"status": "error", "error": "Task cancelled"},
                auth_token=self.auth_token,
            )

        except asyncio.TimeoutError:
            if not coro.done():
                coro.cancel()
            if record.status not in self.tasks.TERMINAL:
                await self.tasks.transition(record.task_id, "timed_out", error="Task timed out")
            return create_message(
                "result",
                self.get_node_id(),
                {"status": "error", "error": "Task timed out"},
                auth_token=self.auth_token,
            )

        except Exception as error:
            if record.status not in self.tasks.TERMINAL:
                await self.tasks.transition(record.task_id, "failed", error=str(error))
            return create_message(
                "result",
                self.get_node_id(),
                {"status": "error", "error": str(error)},
                auth_token=self.auth_token,
            )
        finally:
            self._running_task_futures.pop(record.task_id, None)

    async def handle_client(self, reader, writer):
        """Handle incoming TCP messages with framing, rate-limit, and auth checks."""
        current_task = asyncio.current_task()
        if current_task is not None:
            self._active_client_tasks.add(current_task)

        address = writer.get_extra_info("peername")
        peer_ip = address[0] if isinstance(address, tuple) and address else "unknown"
        logger.debug("Node %s connected to %s", self.get_node_id(), address)

        try:
            async with self._connection_semaphore:
                while True:
                    try:
                        data = await read_bounded_line(reader, max_bytes=MAX_MESSAGE_BYTES)
                    except ValueError as error:
                        err_msg = create_message(
                            "error",
                            self.get_node_id(),
                            {"error": str(error)},
                            auth_token=self.auth_token,
                        )
                        writer.write(encode_message(err_msg).encode("utf-8"))
                        await writer.drain()
                        break

                    if not data:
                        break

                    if not self._check_rate_limit(peer_ip):
                        err_msg = create_message(
                            "error",
                            self.get_node_id(),
                            {"error": "Rate limit exceeded"},
                            auth_token=self.auth_token,
                        )
                        writer.write(encode_message(err_msg).encode("utf-8"))
                        await writer.drain()
                        continue

                    try:
                        message = decode_message(
                            data.decode("utf-8").strip(),
                            auth_token=self.auth_token,
                        )
                    except (UnicodeDecodeError, ValueError, TypeError) as error:
                        err_msg = create_message(
                            "error",
                            self.get_node_id(),
                            {"error": str(error)},
                            auth_token=self.auth_token,
                        )
                        writer.write(encode_message(err_msg).encode("utf-8"))
                        await writer.drain()
                        continue

                    msg_type = message["type"]
                    sender_id = message["sender"]

                    if msg_type == "task":
                        response = await self._execute_remote_task_request(message)

                    elif msg_type == "cancel_task":
                        target_task_id = (
                            message["payload"].get("task_id")
                            if isinstance(message["payload"], dict)
                            else None
                        )
                        cancelled = (
                            await self.cancel_task(target_task_id)
                            if isinstance(target_task_id, str)
                            else False
                        )
                        response = create_message(
                            "cancel_ack",
                            self.get_node_id(),
                            {
                                "status": "cancelled" if cancelled else "not_found",
                                "task_id": target_task_id,
                            },
                            auth_token=self.auth_token,
                        )

                    elif msg_type == "peer_leave":
                        if sender_id != self.get_node_id():
                            self.peer_registry.mark_offline(sender_id)
                            if sender_id in self.scheduler.peer_loads:
                                self.scheduler.set_peer_availability(sender_id, False)
                            self.dht.routing_table.remove_peer(sender_id)
                        response = create_message(
                            "ack",
                            self.get_node_id(),
                            {"status": "peer_leave_ack"},
                            auth_token=self.auth_token,
                        )

                    elif msg_type == "resource_update":
                        payload = message["payload"]
                        if not isinstance(payload, dict):
                            response = create_message(
                                "error",
                                self.get_node_id(),
                                {"error": "resource_update payload must be a JSON object"},
                                auth_token=self.auth_token,
                            )
                        else:
                            self._apply_peer_resource_snapshot(sender_id, payload)
                            response = create_message(
                                "ack",
                                self.get_node_id(),
                                {
                                    "status": "resource_update_received",
                                    "resource": self._local_resource_snapshot(),
                                },
                                auth_token=self.auth_token,
                            )

                    elif msg_type in {"ping", "find_node", "store", "find_value"}:
                        response = await self.dht.handle_message(message)

                    else:
                        response = create_message(
                            "ack",
                            self.get_node_id(),
                            f"Message received: {message['payload']}",
                            auth_token=self.auth_token,
                        )

                    writer.write(encode_message(response).encode("utf-8"))
                    await writer.drain()

        except (OSError, ConnectionError, asyncio.CancelledError):
            pass
        finally:
            if current_task is not None:
                self._active_client_tasks.discard(current_task)
            writer.close()
            try:
                await writer.wait_closed()
            except (OSError, asyncio.CancelledError):
                pass
            logger.debug("Disconnected: %s", address)

    async def start(self):
        """Start this node's TCP server and background maintenance tasks."""
        if self.server is not None:
            raise RuntimeError("Node server is already running")

        self.server = await asyncio.start_server(
            self.handle_client,
            self.host,
            self.port,
            limit=MAX_MESSAGE_BYTES + 1024,
        )
        if self.server.sockets:
            self.port = self.server.sockets[0].getsockname()[1]

        logger.info("MeshWeaver node %s running at %s:%s", self.get_node_id(), self.host, self.port)

        self._resource_task = asyncio.create_task(self._resource_update_loop())
        self._heartbeat_task = asyncio.create_task(self._heartbeat_loop())
        self._dht_task = asyncio.create_task(self._dht_maintenance_loop())

    async def join_network(
        self,
        bootstrap_host,
        bootstrap_port,
        bootstrap_node_id,
    ):
        """Join an existing MeshWeaver network and immediately exchange resource snapshots."""
        bootstrap_peer = Peer(
            node_id=bootstrap_node_id,
            host=bootstrap_host,
            port=bootstrap_port,
        )
        if all(p.node_id != bootstrap_peer.node_id for p in self._bootstrap_peers):
            self._bootstrap_peers.append(bootstrap_peer)

        joined = await self.dht.join(bootstrap_peer)
        await self.broadcast_resource_update()
        return joined

    async def _notify_peers_leave(self):
        """Best-effort departure notification so peers immediately mark this node offline."""
        online = self.peer_registry.get_online_peers()
        if not online:
            return

        async def _notify(peer):
            try:
                await self._send_message(peer, "peer_leave", {"node_id": self.get_node_id()}, timeout=0.5)
            except (OSError, asyncio.TimeoutError, ConnectionError, ValueError):
                pass

        await asyncio.gather(*(_notify(p) for p in online), return_exceptions=True)

    async def stop(self):
        """Gracefully stop this node, notify peers, and clean up all tasks and sockets."""
        if self.server is not None:
            await self._notify_peers_leave()

        for task_attr in ("_resource_task", "_heartbeat_task", "_dht_task"):
            bg_task = getattr(self, task_attr)
            if bg_task is not None:
                bg_task.cancel()
                try:
                    await bg_task
                except asyncio.CancelledError:
                    pass
                setattr(self, task_attr, None)

        for running_task in list(self._running_task_futures.values()):
            if not running_task.done():
                running_task.cancel()
        if self._running_task_futures:
            await asyncio.gather(*self._running_task_futures.values(), return_exceptions=True)
            self._running_task_futures.clear()

        if self.server is not None:
            self.server.close()
            try:
                await self.server.wait_closed()
            except (OSError, asyncio.CancelledError):
                pass
            self.server = None

        if self._active_client_tasks:
            for client_task in list(self._active_client_tasks):
                client_task.cancel()
            await asyncio.gather(*list(self._active_client_tasks), return_exceptions=True)
            self._active_client_tasks.clear()

        logger.info("Node %s stopped", self.get_node_id())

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
        logger.info("Shutting down MeshWeaver node...")
    finally:
        await node.stop()


if __name__ == "__main__":
    asyncio.run(main())


async def handle_client(reader, writer):
    """Backward-compatible standalone client handler."""
    address = writer.get_extra_info("peername")
    logger.debug("Connected to %s", address)

    try:
        while True:
            try:
                data = await read_bounded_line(reader, max_bytes=MAX_MESSAGE_BYTES)
            except ValueError as error:
                err = create_message("error", "MeshWeaver", {"error": str(error)})
                writer.write(encode_message(err).encode("utf-8"))
                await writer.drain()
                break

            if not data:
                break

            try:
                message = decode_message(data.decode("utf-8").strip())

                if message["type"] == "task":
                    try:
                        result = await _run_task_callable(message["payload"])
                        response = create_message(
                            "result",
                            "MeshWeaver",
                            {"status": "success", "result": result},
                        )
                    except Exception as error:
                        response = create_message(
                            "result",
                            "MeshWeaver",
                            {"status": "error", "error": str(error)},
                        )
                else:
                    response = create_message(
                        "ack",
                        "MeshWeaver",
                        f"Message received: {message['payload']}",
                    )

                writer.write(encode_message(response).encode("utf-8"))
                await writer.drain()

            except (UnicodeDecodeError, ValueError, TypeError) as error:
                err = create_message("error", "MeshWeaver", {"error": str(error)})
                writer.write(encode_message(err).encode("utf-8"))
                await writer.drain()

    except (OSError, ConnectionError, asyncio.CancelledError):
        pass
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except (OSError, asyncio.CancelledError):
            pass
