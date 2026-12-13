"""Command-line interface for starting and inspecting MeshWeaver nodes."""
import argparse
import asyncio
import json
import signal

from meshweaver import MeshNode


async def _serve(args):
    node = MeshNode(host=args.host, port=args.port, node_id=args.node_id)
    await node.start()
    if args.bootstrap_host:
        await node.join_network(args.bootstrap_host, args.bootstrap_port, args.bootstrap_id)
    print(json.dumps(node.get_status(), indent=2))
    stopped = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stopped.set)
        except NotImplementedError:
            pass
    try:
        await stopped.wait()
    finally:
        await node.stop()


def main():
    parser = argparse.ArgumentParser(prog="meshweaver", description="Peer-to-peer distributed task framework")
    sub = parser.add_subparsers(dest="command", required=True)
    start = sub.add_parser("start", help="start a node")
    start.add_argument("--host", default="127.0.0.1")
    start.add_argument("--port", type=int, default=8888)
    start.add_argument("--node-id")
    start.add_argument("--bootstrap-host")
    start.add_argument("--bootstrap-port", type=int, default=8888)
    start.add_argument("--bootstrap-id", default="bootstrap-node")
    args = parser.parse_args()
    if args.command == "start":
        asyncio.run(_serve(args))


if __name__ == "__main__":
    main()
