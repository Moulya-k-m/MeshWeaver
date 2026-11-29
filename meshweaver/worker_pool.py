"""Multi-worker task distribution for MeshWeaver."""

import asyncio
import logging

from meshweaver.broker import start_client

logger = logging.getLogger(__name__)


class WorkerPool:
    """Manage localhost workers using round-robin scheduling."""

    def __init__(self):
        self.workers = {}
        self.cursor = 0
        self.closed = False
        self.lock = asyncio.Lock()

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
            }

            logger.info(
                "Worker registered | port=%s", port
            )

            return True

    async def check_workers(self, timeout=1.0):
        """Check availability of all registered workers."""

        async with self.lock:
            if self.closed:
                raise RuntimeError("Worker pool is closed")

            entries = list(self.workers.items())

            results = await asyncio.gather(
                *(
                    entry["client"].check_health(
                        timeout=timeout
                    )
                    for _, entry in entries
                ),
                return_exceptions=True,
            )

            health = {}

            for (port, entry), result in zip(
                entries, results
            ):
                entry["healthy"] = result is True
                health[port] = entry["healthy"]

            return health

    async def submit(
        self, function, *args,
        timeout=2.0, retries=2, **kwargs
    ):
        """Distribute a task to an available worker."""

        async with self.lock:
            if self.closed:
                raise RuntimeError("Worker pool is closed")

            ports = list(self.workers)

            if not ports:
                raise RuntimeError(
                    "No workers registered"
                )

            selected = None

            for _ in range(len(ports)):
                index = self.cursor % len(ports)
                self.cursor = (index + 1) % len(ports)

                port = ports[index]
                entry = self.workers[port]

                if entry["healthy"] is True:
                    selected = (port, entry)
                    break

            if selected is None:
                raise RuntimeError(
                    "No healthy workers available"
                )

            port, entry = selected
            entry["assigned"] += 1

        logger.info(
            "Task assigned | worker_port=%s", port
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

            self.closed = True

            for entry in self.workers.values():
                entry["transport"].close()

            logger.info("Worker pool closed")
