"""Run a local node and expose its optional FastAPI control plane."""
import argparse
import asyncio

import uvicorn
from meshweaver import MeshNode
from meshweaver.api import create_app


def register_builtin_demo_tasks(node: MeshNode):
    """Register safe sample computational functions for live demonstrations."""

    def square(x):
        return x * x

    def square_sum(*values):
        return sum(v * v for v in values)

    def fibonacci(n):
        n = int(n)
        if n < 0 or n > 1000:
            raise ValueError("n must be between 0 and 1000")
        a, b = 0, 1
        for _ in range(n):
            a, b = b, a + b
        return a

    def prime_count(limit):
        limit = int(limit)
        if limit < 2:
            return 0
        if limit > 200_000:
            raise ValueError("limit must be <= 200000")
        sieve = [True] * (limit + 1)
        sieve[0] = sieve[1] = False
        for i in range(2, int(limit**0.5) + 1):
            if sieve[i]:
                sieve[i * i :: i] = [False] * len(sieve[i * i :: i])
        return sum(sieve)

    node.register_task("square", square)
    node.register_task("square_sum", square_sum)
    node.register_task("fibonacci", fibonacci)
    node.register_task("prime_count", prime_count)


async def run(args):
    capabilities = [c.strip() for c in args.capabilities.split(",") if c.strip()] if args.capabilities else []
    node = MeshNode(
        args.host,
        args.port,
        args.node_id,
        max_concurrent_tasks=args.max_tasks,
        capabilities=capabilities,
        auth_token=args.auth_token,
    )
    if args.register_demo_tasks:
        register_builtin_demo_tasks(node)
    await node.start()
    if args.bootstrap_host:
        await node.join_network(args.bootstrap_host, args.bootstrap_port, args.bootstrap_id)
    config = uvicorn.Config(
        create_app(node, api_key=args.api_key),
        host=args.api_host,
        port=args.api_port,
        log_level="info",
    )
    server = uvicorn.Server(config)
    try:
        await server.serve()
    finally:
        await node.stop()


def main():
    parser = argparse.ArgumentParser(description="Run MeshWeaver node + Control API")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8888)
    parser.add_argument("--node-id")
    parser.add_argument("--bootstrap-host")
    parser.add_argument("--bootstrap-port", type=int, default=8888)
    parser.add_argument("--bootstrap-id", default="bootstrap-node")
    parser.add_argument("--api-host", default="127.0.0.1")
    parser.add_argument("--api-port", type=int, default=8000)
    parser.add_argument("--api-key", default=None)
    parser.add_argument("--auth-token", default=None)
    parser.add_argument("--capabilities", default="")
    parser.add_argument("--max-tasks", type=int, default=8)
    parser.add_argument("--register-demo-tasks", action="store_true")
    asyncio.run(run(parser.parse_args()))


if __name__ == "__main__":
    main()
