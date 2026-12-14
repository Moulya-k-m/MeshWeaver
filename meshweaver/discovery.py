"""Localhost worker discovery for MeshWeaver."""

import asyncio
import math
import logging

from meshweaver.broker import start_client

logger = logging.getLogger(__name__)


def validate_ports(ports):
    """Validate and deduplicate candidate worker ports."""

    unique_ports = []

    for port in ports:
        if (
            isinstance(port, bool)
            or not isinstance(port, int)
            or not 1 <= port <= 65535
        ):
            raise ValueError("Invalid worker port")

        if port not in unique_ports:
            unique_ports.append(port)

        if len(unique_ports) > 256:
            raise ValueError("Maximum 256 candidate ports allowed")

    return unique_ports


async def discover_workers(
    ports,
    timeout=0.3,
    concurrency=16,
):
    """Discover responsive workers on configured localhost ports."""

    ports = validate_ports(ports)

    if (
        isinstance(timeout, bool)
        or not isinstance(timeout, (int, float))
        or not math.isfinite(timeout)
        or timeout <= 0
    ):
        raise ValueError("Invalid discovery timeout")

    if (
        isinstance(concurrency, bool)
        or not isinstance(concurrency, int)
        or not 1 <= concurrency <= 64
    ):
        raise ValueError("Invalid discovery concurrency")

    semaphore = asyncio.Semaphore(concurrency)

    async def probe(port):
        async with semaphore:
            transport = None

            try:
                transport, client = await start_client(
                    port=port
                )

                healthy = await client.check_health(
                    timeout=timeout
                )

                if healthy:
                    logger.info(
                        "Worker discovered | port=%s",
                        port,
                    )
                    return port

            except OSError:
                logger.debug(
                    "Worker unreachable | port=%s",
                    port,
                )

            finally:
                if transport is not None:
                    transport.close()

            return None

    results = await asyncio.gather(
        *(probe(port) for port in ports)
    )

    return [
        port for port in results
        if port is not None
    ]


async def register_discovered_workers(
    pool,
    ports,
    timeout=0.3,
    concurrency=16,
):
    """Discover workers and register them with a worker pool."""

    if pool.closed:
        raise RuntimeError("Worker pool is closed")

    discovered = await discover_workers(
        ports,
        timeout=timeout,
        concurrency=concurrency,
    )

    registered = []

    for port in discovered:
        added = await pool.add_worker(port)

        if added:
            registered.append(port)

    health = await pool.check_workers(
        timeout=timeout
    ) if pool.workers else {}

    return {
        "discovered": discovered,
        "registered": registered,
        "healthy": [
            port for port in discovered
            if health.get(port) is True
        ],
    }
