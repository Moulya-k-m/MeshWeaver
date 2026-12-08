"""Multi-worker task distribution for MeshWeaver."""

import asyncio
import logging
import math
import uuid
from collections import OrderedDict

from meshweaver.broker import start_client
from meshweaver.task_storage import TaskStorage

logger = logging.getLogger(__name__)


class WorkerPool:
    """Manage localhost workers using configurable scheduling."""

    _HEALTH_CHECK_SKIPPED = object()

    SUPPORTED_STRATEGIES = (
        "round_robin",
        "least_loaded",
    )

    def __init__(
        self,
        strategy="round_robin",
        backoff_initial=0.5,
        backoff_max=8.0,
        failure_threshold=1,
        history_limit=256,
        database_path=None,
    ):
        if (
            isinstance(failure_threshold, bool)
            or not isinstance(failure_threshold, int)
            or failure_threshold < 1
        ):
            raise ValueError(
                "Failure threshold must be a positive integer"
            )

        self.failure_threshold = failure_threshold

        self._validate_monitor_value(
            backoff_initial, "Initial backoff"
        )
        self._validate_monitor_value(
            backoff_max, "Maximum backoff"
        )

        if backoff_initial > backoff_max:
            raise ValueError(
                "Initial backoff cannot exceed maximum backoff"
            )

        self.backoff_initial = float(backoff_initial)
        self.backoff_max = float(backoff_max)
        self._validate_strategy(strategy)
        self.strategy = strategy
        self.workers = {}
        self.cursor = 0
        self.closed = False
        self.lock = asyncio.Lock()

        if (
            isinstance(history_limit, bool)
            or not isinstance(history_limit, int)
            or history_limit < 1
        ):
            raise ValueError(
                "History limit must be a positive integer"
            )

        self.history_limit = history_limit
        self.task_routes = {}
        self.finished_routes = OrderedDict()
        self.evicted_routes = 0

        self.storage_errors = 0

        self.task_storage = (
            TaskStorage(database_path)
            if database_path is not None
            else None
        )

        self.monitor_task = None
        self.monitor_interval = None
        self.monitor_timeout = None
        self.monitor_cycles = 0
        self.monitor_errors = 0
        self.unavailable_events = 0
        self.recovery_events = 0
        self.last_health_check = None

    async def add_worker(self, port):
        """Register a worker connection."""

        if (
            isinstance(port, bool)
            or not isinstance(port, int)
            or not 1 <= port <= 65535
        ):
            raise ValueError("Invalid worker port")

        async with self.lock:
            if self.closed:
                raise RuntimeError("Worker pool is closed")

            if port in self.workers:
                return False

            transport, client = await start_client(
                port=port
            )

            self.workers[port] = {
                "transport": transport,
                "client": client,
                "healthy": None,
                "assigned": 0,
                "successful": 0,
                "failed": 0,
                "reconnect_attempts": 0,
                "reconnect_delay": 0.0,
                "next_reconnect_at": 0.0,
                "reconnect_skipped": 0,
                "consecutive_failures": 0,
                "total_health_failures": 0,
            }

            logger.info(
                "Worker registered | port=%s", port
            )

            return True


    @staticmethod
    def _now():
        """Return monotonic event-loop time."""
        return asyncio.get_running_loop().time()

    def _reset_backoff(self, entry):
        """Reset consecutive reconnection attempts."""
        entry["reconnect_attempts"] = 0
        entry["reconnect_delay"] = 0.0
        entry["next_reconnect_at"] = 0.0

    def _schedule_backoff(self, port, entry):
        """Schedule the next reconnection attempt."""
        previous = entry["reconnect_delay"]

        delay = (
            self.backoff_initial
            if previous == 0
            else min(previous * 2, self.backoff_max)
        )

        entry["reconnect_delay"] = delay
        entry["next_reconnect_at"] = self._now() + delay

        logger.info(
            "Reconnection backoff | port=%s | delay=%.3fs",
            port,
            delay,
        )

    async def _refresh_worker_health(
        self, port, entry, timeout
    ):
        """Refresh worker health with bounded reconnection backoff."""

        pending = self._pending_tasks(entry)

        if (
            entry["healthy"] is False
            and pending == 0
            and entry.get("control_operations", 0) == 0
        ):

            if self._now() < entry["next_reconnect_at"]:
                entry["reconnect_skipped"] += 1
                return self._HEALTH_CHECK_SKIPPED

            entry["reconnect_attempts"] += 1

            try:
                transport, client = await start_client(
                    port=port
                )

                old_transport = entry["transport"]

                entry["transport"] = transport
                entry["client"] = client

                old_transport.close()

                healthy = await client.check_health(
                    timeout=timeout
                )

            except Exception:
                logger.warning(
                    "Worker reconnection failed | port=%s",
                    port,
                )
                healthy = False

            if healthy is True:
                self._reset_backoff(entry)
                return True

            self._schedule_backoff(port, entry)
            return False

        healthy = await entry["client"].check_health(
            timeout=timeout
        )

        if healthy is True:
            self._reset_backoff(entry)

        return healthy

    def get_reconnection_status(self):
        """Return per-worker reconnection backoff statistics."""

        now = self._now()

        return {
            port: {
                "healthy": entry["healthy"],
                "attempts": entry["reconnect_attempts"],
                "delay": entry["reconnect_delay"],
                "retry_in": max(
                    0.0,
                    entry["next_reconnect_at"] - now,
                ),
                "skipped": entry["reconnect_skipped"],
            }
            for port, entry in self.workers.items()
        }


    def get_failure_status(self):
        """Return per-worker consecutive failure statistics."""

        return {
            port: {
                "healthy": entry["healthy"],
                "consecutive_failures": entry.get(
                    "consecutive_failures", 0
                ),
                "total_health_failures": entry.get(
                    "total_health_failures", 0
                ),
                "failure_threshold": self.failure_threshold,
                "suspect": (
                    entry["healthy"] is True
                    and entry.get(
                        "consecutive_failures", 0
                    ) > 0
                ),
            }
            for port, entry in self.workers.items()
        }

    async def check_workers(self, timeout=1.0):
        """Check availability of all registered workers."""

        async with self.lock:
            if self.closed:
                raise RuntimeError("Worker pool is closed")

            entries = list(self.workers.items())

            results = await asyncio.gather(
                *(
                    self._refresh_worker_health(port, entry, timeout)
                    for port, entry in entries
                ),
                return_exceptions=True,
            )

            health = {}

            for (port, entry), result in zip(
                entries, results
            ):
                previous = entry["healthy"]

                entry.setdefault("consecutive_failures", 0)
                entry.setdefault("total_health_failures", 0)

                if result is self._HEALTH_CHECK_SKIPPED:
                    health[port] = previous
                    continue

                if result is True:
                    entry["consecutive_failures"] = 0
                    current = True

                else:
                    entry["consecutive_failures"] += 1
                    entry["total_health_failures"] += 1

                    failures = entry["consecutive_failures"]

                    if previous is False:
                        current = False

                    elif failures >= self.failure_threshold:
                        current = False

                    else:
                        current = previous

                        logger.warning(
                            "Worker heartbeat failure | "
                            "port=%s | consecutive=%s/%s",
                            port,
                            failures,
                            self.failure_threshold,
                        )

                entry["healthy"] = current
                health[port] = current

                if previous is not False and current is False:
                    self._schedule_backoff(port, entry)
                    self.unavailable_events += 1

                    logger.warning(
                        "Worker unavailable | port=%s",
                        port,
                    )

                elif previous is False and current is True:
                    self.recovery_events += 1

                    logger.info(
                        "Worker recovered | port=%s",
                        port,
                    )

                elif previous is None and current is True:
                    logger.info(
                        "Worker healthy | port=%s",
                        port,
                    )

            self.last_health_check = (
                asyncio.get_running_loop().time()
            )

            return health


    @staticmethod
    def _validate_monitor_value(value, name):
        """Validate monitoring configuration."""

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value <= 0
        ):
            raise ValueError(
                f"{name} must be a positive finite number"
            )

    async def start_monitoring(
        self, interval=1.0, timeout=0.5
    ):
        """Start periodic background health checks."""

        self._validate_monitor_value(
            interval, "Monitoring interval"
        )

        self._validate_monitor_value(
            timeout, "Health check timeout"
        )

        async with self.lock:
            if self.closed:
                raise RuntimeError("Worker pool is closed")

            if (
                self.monitor_task is not None
                and not self.monitor_task.done()
            ):
                return False

            self.monitor_interval = interval
            self.monitor_timeout = timeout

            self.monitor_task = asyncio.create_task(
                self._monitor_loop(interval, timeout)
            )

            logger.info(
                "Worker monitoring started | "
                "interval=%s | timeout=%s",
                interval,
                timeout,
            )

            return True

    async def _monitor_loop(self, interval, timeout):
        """Continuously refresh registered worker health."""

        try:
            while not self.closed:
                try:
                    await self.check_workers(
                        timeout=timeout
                    )

                    self.monitor_cycles += 1

                except asyncio.CancelledError:
                    raise

                except Exception:
                    if self.closed:
                        break

                    self.monitor_errors += 1

                    logger.exception(
                        "Worker monitoring cycle failed"
                    )

                await asyncio.sleep(interval)

        finally:
            logger.info(
                "Worker monitoring loop stopped"
            )

    async def stop_monitoring(self):
        """Cancel and await the background monitor."""

        async with self.lock:
            task = self.monitor_task

            if task is None:
                return False

            if not task.done():
                task.cancel()

            await asyncio.gather(
                task,
                return_exceptions=True,
            )

            self.monitor_task = None

            logger.info("Worker monitoring stopped")

            return True

    def get_monitoring_status(self):
        """Return monitoring state and health statistics."""

        active = (
            self.monitor_task is not None
            and not self.monitor_task.done()
        )

        return {
            "active": active,
            "interval": self.monitor_interval,
            "timeout": self.monitor_timeout,
            "cycles": self.monitor_cycles,
            "errors": self.monitor_errors,
            "failure_threshold": self.failure_threshold,
            "suspect_workers": sum(
                entry["healthy"] is True
                and entry.get("consecutive_failures", 0) > 0
                for entry in self.workers.values()
            ),
            "total_health_failures": sum(
                entry.get("total_health_failures", 0)
                for entry in self.workers.values()
            ),
            "registered_workers": len(self.workers),
            "healthy_workers": sum(
                entry["healthy"] is True
                for entry in self.workers.values()
            ),
            "unavailable_workers": sum(
                entry["healthy"] is False
                for entry in self.workers.values()
            ),
            "unchecked_workers": sum(
                entry["healthy"] is None
                for entry in self.workers.values()
            ),
            "unavailable_events": self.unavailable_events,
            "recovery_events": self.recovery_events,
            "last_health_check": self.last_health_check,
        }


    @classmethod
    def _validate_strategy(cls, strategy):
        """Validate the requested scheduling strategy."""

        if (
            not isinstance(strategy, str)
            or strategy not in cls.SUPPORTED_STRATEGIES
        ):
            raise ValueError(
                "Unsupported scheduling strategy"
            )

    async def set_scheduling_strategy(self, strategy):
        """Change the scheduling strategy safely."""

        self._validate_strategy(strategy)

        async with self.lock:
            if self.closed:
                raise RuntimeError("Worker pool is closed")

            if self.strategy == strategy:
                return False

            previous = self.strategy
            self.strategy = strategy

            logger.info(
                "Scheduling strategy changed | "
                "previous=%s | current=%s",
                previous,
                strategy,
            )

            return True

    @staticmethod
    def _pending_tasks(entry):
        """Calculate the local pending workload."""

        return (
            entry["assigned"]
            - entry["successful"]
            - entry["failed"]
        )

    def _select_worker(self):
        """Select a healthy worker using the active strategy."""

        ports = list(self.workers)

        if not ports:
            raise RuntimeError("No workers registered")

        healthy_ports = [
            port
            for port in ports
            if self.workers[port]["healthy"] is True
        ]

        if not healthy_ports:
            raise RuntimeError(
                "No healthy workers available"
            )

        minimum_load = None

        if self.strategy == "least_loaded":
            minimum_load = min(
                self._pending_tasks(self.workers[port])
                for port in healthy_ports
            )

        for _ in range(len(ports)):
            index = self.cursor % len(ports)
            self.cursor = (index + 1) % len(ports)

            port = ports[index]
            entry = self.workers[port]

            if entry["healthy"] is not True:
                continue

            if (
                minimum_load is not None
                and self._pending_tasks(entry) != minimum_load
            ):
                continue

            return port, entry

        raise RuntimeError(
            "No eligible workers available"
        )

    def get_scheduling_status(self):
        """Return scheduling strategy and workload statistics."""

        healthy_entries = [
            entry
            for entry in self.workers.values()
            if entry["healthy"] is True
        ]

        workloads = [
            self._pending_tasks(entry)
            for entry in healthy_entries
        ]

        return {
            "strategy": self.strategy,
            "supported_strategies": list(
                self.SUPPORTED_STRATEGIES
            ),
            "registered_workers": len(self.workers),
            "healthy_workers": len(healthy_entries),
            "total_pending": sum(
                self._pending_tasks(entry)
                for entry in self.workers.values()
            ),
            "minimum_healthy_load": (
                min(workloads) if workloads else None
            ),
            "maximum_healthy_load": (
                max(workloads) if workloads else None
            ),
            "worker_loads": {
                port: self._pending_tasks(entry)
                for port, entry in self.workers.items()
            },
        }

    async def submit(
        self, function, *args,
        timeout=2.0, retries=2, **kwargs
    ):
        """Distribute a task to an available worker."""

        async with self.lock:
            if self.closed:
                raise RuntimeError("Worker pool is closed")

            port, entry = self._select_worker()
            strategy = self.strategy
            entry["assigned"] += 1

        logger.info(
            "Task assigned | worker_port=%s | strategy=%s",
            port,
            strategy,
        )

        try:
            result = await entry["client"].submit(
                function,
                *args,
                timeout=timeout,
                retries=retries,
                **kwargs,
            )

            entry["successful"] += 1
            return result

        except (Exception, asyncio.CancelledError):
            entry["failed"] += 1
            raise


    @staticmethod
    def _validate_task_id(task_id):
        if (
            not isinstance(task_id, str)
            or not 0 < len(task_id) <= 64
        ):
            raise ValueError("Invalid task id")

    def get_active_task_ids(self):
        return [
            task_id
            for task_id, route in self.task_routes.items()
            if route["active"]
        ]

    def get_task_worker(self, task_id):
        self._validate_task_id(task_id)

        route = self.task_routes.get(task_id)

        if route is None:
            return None

        return route["port"]


    def _prune_task_history(self):
        """Evict oldest finished routes beyond capacity."""

        while len(self.finished_routes) > self.history_limit:

            task_id, _ = self.finished_routes.popitem(
                last=False
            )

            self.task_routes.pop(task_id, None)

            self.evicted_routes += 1

            logger.info(
                "Finished task route evicted | task_id=%s",
                task_id,
            )

    def get_task_history_stats(self):
        """Return local task routing history statistics."""

        active = sum(
            1
            for route in self.task_routes.values()
            if route["active"]
        )

        return {
            "history_limit": self.history_limit,
            "active_routes": active,
            "finished_routes": len(self.finished_routes),
            "total_routes": len(self.task_routes),
            "evicted_routes": self.evicted_routes,
            "control_operations": sum(
                entry.get("control_operations", 0)
                for entry in self.workers.values()
            ),
        }

    async def submit_tracked(
        self,
        function,
        *args,
        timeout=2.0,
        retries=2,
        **kwargs,
    ):
        self._validate_monitor_value(
            timeout, "Task timeout"
        )

        if (
            isinstance(retries, bool)
            or not isinstance(retries, int)
            or retries < 0
        ):
            raise ValueError("Invalid retry count")

        async with self.lock:
            if self.closed:
                raise RuntimeError("Worker pool is closed")

            port, entry = self._select_worker()
            client = entry["client"]
            task_id = uuid.uuid4().hex

            if self.task_storage is not None:

                try:
                    self.task_storage.record_submission(
                        task_id,
                        port,
                    )

                except Exception:
                    self.storage_errors += 1

                    logger.exception(
                        "Persistent submission recording failed"
                    )

                    raise

            entry["assigned"] += 1

            route = {
                "port": port,
                "client": client,
                "active": True,
            }

            self.task_routes[task_id] = route

            submission = asyncio.create_task(
                client._submit_with_id(
                    task_id,
                    function,
                    args,
                    kwargs,
                    timeout,
                    retries,
                )
            )

            route["submission"] = submission

            def finalize(task):
                route["active"] = False

                error = None

                if task.cancelled():

                    entry["failed"] += 1
                    state = "CANCELLED"
                    error = "Local submission cancelled"

                elif task.exception() is not None:

                    entry["failed"] += 1

                    exception = task.exception()

                    error = (
                        f"{type(exception).__name__}: "
                        f"{exception}"
                    )

                    if (
                        isinstance(exception, RuntimeError)
                        and str(exception) == "Task cancelled"
                    ):
                        state = "CANCELLED"
                    else:
                        state = "FAILED"

                else:

                    entry["successful"] += 1
                    state = "COMPLETED"

                if self.task_storage is not None:

                    try:
                        updated = (
                            self.task_storage.record_completion(
                                task_id,
                                state,
                                error,
                            )
                        )

                        if not updated:
                            raise RuntimeError(
                                "Persistent task record unavailable"
                            )

                    except Exception:

                        self.storage_errors += 1

                        logger.exception(
                            "Persistent completion recording failed"
                        )

                route.pop("submission", None)

                self.finished_routes[task_id] = None

                self._prune_task_history()

            submission.add_done_callback(finalize)

            logger.info(
                "Tracked task assigned | task_id=%s | port=%s",
                task_id,
                port,
            )

        return task_id, submission

    async def cancel_task(
        self, task_id, timeout=1.0, retries=2
    ):
        self._validate_task_id(task_id)

        self._validate_monitor_value(
            timeout, "Cancellation timeout"
        )

        if (
            isinstance(retries, bool)
            or not isinstance(retries, int)
            or retries < 0
        ):
            raise ValueError("Invalid retry count")

        async with self.lock:
            if self.closed:
                raise RuntimeError("Worker pool is closed")

            route = self.task_routes.get(task_id)

            if route is None:
                return False

            if not route["active"]:
                return False

            if route["submission"].done():
                return False

            entry = self.workers.get(route["port"])

            if (
                entry is None
                or entry["client"] is not route["client"]
            ):
                raise RuntimeError(
                    "Original task connection unavailable"
                )

            client = route["client"]
            submission = route["submission"]

            entry["control_operations"] = (
                entry.get("control_operations", 0) + 1
            )

        try:

            # Give a newly scheduled submission a send opportunity.
            await asyncio.sleep(0)

            if submission.done():
                return False

            return await client.cancel_task(
                task_id,
                timeout=timeout,
                retries=retries,
            )

        finally:

            entry["control_operations"] -= 1


    async def query_task_status(
        self, task_id, timeout=1.0, retries=2
    ):
        """Retrieve remote status for a tracked task."""

        self._validate_task_id(task_id)

        self._validate_monitor_value(
            timeout, "Status query timeout"
        )

        if (
            isinstance(retries, bool)
            or not isinstance(retries, int)
            or retries < 0
        ):
            raise ValueError("Invalid retry count")

        async with self.lock:

            if self.closed:
                raise RuntimeError("Worker pool is closed")

            route = self.task_routes.get(task_id)

            if route is None:
                return None

            entry = self.workers.get(route["port"])

            if (
                entry is None
                or entry["client"] is not route["client"]
            ):
                raise RuntimeError(
                    "Original task connection unavailable"
                )

            client = route["client"]

            entry["control_operations"] = (
                entry.get("control_operations", 0) + 1
            )

        try:

            return await client.query_task_status(
                task_id,
                timeout=timeout,
                retries=retries,
            )

        finally:

            entry["control_operations"] -= 1

    def get_persisted_task(self, task_id):
        """Retrieve historical submission metadata."""

        if self.task_storage is None:
            raise RuntimeError(
                "Persistent storage is disabled"
            )

        return self.task_storage.get_task(task_id)

    def list_persisted_tasks(
        self,
        state=None,
        limit=100,
    ):
        """List historical submissions."""

        if self.task_storage is None:
            raise RuntimeError(
                "Persistent storage is disabled"
            )

        return self.task_storage.list_tasks(
            state=state,
            limit=limit,
        )

    def get_persistence_status(self):
        """Return storage configuration and statistics."""

        return {
            "enabled": self.task_storage is not None,
            "database_path": (
                str(self.task_storage.database_path)
                if self.task_storage is not None
                else None
            ),
            "storage_errors": self.storage_errors,
            "statistics": (
                self.task_storage.get_statistics()
                if self.task_storage is not None
                else None
            ),
        }

    def get_worker_stats(self):
        """Return worker health and distribution metrics."""

        return {
            port: {
                "healthy": entry["healthy"],
                "assigned": entry["assigned"],
                "successful": entry["successful"],
                "failed": entry["failed"],
                "pending": (
                    entry["assigned"]
                    - entry["successful"]
                    - entry["failed"]
                ),
            }
            for port, entry in self.workers.items()
        }

    async def close(self):
        """Close idle client connections safely."""

        async with self.lock:
            if self.closed:
                return

            if any(
                entry["assigned"]
                > entry["successful"] + entry["failed"]
                for entry in self.workers.values()
            ):
                raise RuntimeError(
                    "Cannot close pool with pending tasks"
                )

            if any(
                entry.get("control_operations", 0) > 0
                for entry in self.workers.values()
            ):
                raise RuntimeError(
                    "Cannot close pool with pending control operations"
                )

            self.closed = True

            task = self.monitor_task

            if task is not None:
                if not task.done():
                    task.cancel()

                await asyncio.gather(
                    task,
                    return_exceptions=True,
                )

                self.monitor_task = None

                logger.info(
                    "Background monitoring cleaned up"
                )

            for entry in self.workers.values():
                entry["transport"].close()

            logger.info("Worker pool closed")
