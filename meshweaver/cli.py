"""Command-line interface for starting and inspecting MeshWeaver nodes."""
import argparse
import asyncio
import json
import signal
import urllib.error
import urllib.request

from meshweaver import MeshNode


async def _serve(args):
    capabilities = [c.strip() for c in args.capabilities.split(",") if c.strip()] if args.capabilities else []
    node = MeshNode(
        host=args.host,
        port=args.port,
        node_id=args.node_id,
        max_concurrent_tasks=args.max_tasks,
        capabilities=capabilities,
        auth_token=args.auth_token,
    )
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
    except KeyboardInterrupt:
        pass
    finally:
        await node.stop()


def _http_json(url, method="GET", body=None, api_key=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["X-API-Key"] = api_key
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    parser = argparse.ArgumentParser(prog="meshweaver", description="Peer-to-peer distributed task framework")
    sub = parser.add_subparsers(dest="command", required=True)

    start = sub.add_parser("start", help="start a MeshWeaver node")
    start.add_argument("--host", default="127.0.0.1")
    start.add_argument("--port", type=int, default=8888)
    start.add_argument("--node-id")
    start.add_argument("--bootstrap-host")
    start.add_argument("--bootstrap-port", type=int, default=8888)
    start.add_argument("--bootstrap-id", default="bootstrap-node")
    start.add_argument("--capabilities", default="")
    start.add_argument("--max-tasks", type=int, default=8)
    start.add_argument("--auth-token", default=None)

    status_cmd = sub.add_parser("status", help="inspect a running node via Control API")
    status_cmd.add_argument("--api-url", default="http://127.0.0.1:8000")
    status_cmd.add_argument("--api-key", default=None)

    submit_cmd = sub.add_parser("submit", help="submit a task via Control API")
    submit_cmd.add_argument("--api-url", default="http://127.0.0.1:8000")
    submit_cmd.add_argument("--api-key", default=None)
    submit_cmd.add_argument("--operation", required=True)
    submit_cmd.add_argument("--args", nargs="*", default=[])
    submit_cmd.add_argument("--priority", type=int, default=2, choices=[1, 2, 3, 4])
    submit_cmd.add_argument("--timeout", type=float, default=30.0)

    args = parser.parse_args()
    if args.command == "start":
        try:
            asyncio.run(_serve(args))
        except KeyboardInterrupt:
            pass
    elif args.command == "status":
        out = _http_json(args.api_url.rstrip("/") + "/status", api_key=args.api_key)
        print(json.dumps(out, indent=2))
    elif args.command == "submit":
        parsed_args = []
        for raw in args.args:
            try:
                parsed_args.append(json.loads(raw))
            except ValueError:
                parsed_args.append(raw)
        out = _http_json(
            args.api_url.rstrip("/") + "/tasks",
            method="POST",
            body={
                "operation": args.operation,
                "args": parsed_args,
                "priority": args.priority,
                "timeout": args.timeout,
            },
            api_key=args.api_key,
        )
        print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
