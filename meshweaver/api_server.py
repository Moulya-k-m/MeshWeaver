"""Run a local node and expose its optional FastAPI control plane."""
import argparse
import asyncio

import uvicorn
from meshweaver import MeshNode
from meshweaver.api import create_app


async def run(args):
    node = MeshNode(args.host, args.port, args.node_id)
    await node.start()
    if args.bootstrap_host:
        await node.join_network(args.bootstrap_host, args.bootstrap_port, args.bootstrap_id)
    config = uvicorn.Config(create_app(node), host=args.api_host, port=args.api_port, log_level="info")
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
    asyncio.run(run(parser.parse_args()))


if __name__ == "__main__":
    main()
