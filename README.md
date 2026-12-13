# MeshWeaver

**An asynchronous peer-to-peer Python task execution framework and monitoring demo.**

MeshWeaver is an educational distributed-computing prototype. It lets Python processes discover peers over TCP, exchange resource snapshots, choose a low-load worker, execute named tasks remotely, and inspect node/task state through an optional API and dashboard.

## What is implemented

- Async TCP networking using `asyncio` and newline-delimited JSON messages.
- Versioned message envelopes and a 1 MiB wire-message limit.
- Unique node identities and peer registry.
- SHA-256-derived 256-bit IDs and Kademlia-style XOR routing buckets.
- Bounded iterative peer discovery and bounded multi-peer DHT value lookup.
- CPU/RAM monitoring and scheduling that ignores stale metrics and can apply CPU/RAM limits.
- Heartbeat-based peer availability tracking.
- Built-in remote operations: `add`, `multiply`, `divide`.
- Named trusted function registration (`register_task`) without transferring executable Python or pickle payloads.
- In-memory task lifecycle tracking: pending, scheduled, running, completed, failed, timed out, cancelled (cancel transition primitive).
- Optional FastAPI control API and Streamlit monitoring dashboard.
- CLI, examples, tests, architecture/security docs, and a local benchmark script.

## Quick start

Python 3.10 or newer is recommended.

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -e ".[test]"
python -m pytest -q
```

Start a worker node:

```bash
meshweaver start --host 127.0.0.1 --port 8889 --node-id worker
```

Start a second node and join the worker (in another terminal):

```bash
meshweaver start --host 127.0.0.1 --port 8890 --node-id client --bootstrap-host 127.0.0.1 --bootstrap-port 8889 --bootstrap-id worker
```

The CLI keeps each node running until Ctrl+C. For a self-contained demo of remote function registration, run:

```bash
python examples/registered_task_demo.py
```

## Python API

```python
import asyncio
from meshweaver import MeshNode

async def main():
    worker = MeshNode(port=18889, node_id="worker")
    client = MeshNode(port=18888, node_id="client")
    await worker.start()
    await client.start()
    try:
        await client.join_network("127.0.0.1", 18889, "worker")
        # A fresh load snapshot is required before a peer is schedulable.
        client.scheduler.update_peer_load("worker", cpu_percent=10, memory_percent=20)
        print(await client.submit_task("add", [10, 20, 30]))
        print(client.list_tasks())
    finally:
        await client.stop()
        await worker.stop()

asyncio.run(main())
```

For custom functions, register the same function name on the nodes that may execute it:

```python
def square(x):
    return x * x

worker.register_task("square", square)
client.register_task("square", square)
# await client.submit_task("square", [12])
```

Only register trusted functions. MeshWeaver deliberately does not run arbitrary submitted Python source or unpickle remote callables.

## Optional monitoring dashboard

Install the extras:

```bash
pip install -e ".[dashboard]"
```

Run a node plus local control API:

```bash
python -m meshweaver.api_server --host 127.0.0.1 --port 8888 --api-host 127.0.0.1 --api-port 8000
```

In another terminal:

```bash
streamlit run meshweaver/dashboard.py
```

The dashboard reads node status, peer information, and task history from the API. If no schedulable peer is available, task submission falls back to execution on the API's own node so a single-node demo still works; the dashboard labels this as local execution. When a peer is available, MeshWeaver routes the task to that peer. The API has no authentication in this prototype; keep it bound to localhost.

## Useful commands

```bash
python -m pytest -q
python examples/day8_demo.py
python examples/registered_task_demo.py
python benchmarks/benchmark_local.py
```

## Project layout

```text
meshweaver/       Core node, TCP protocol, DHT, scheduler, tasks, API and dashboard
examples/         Small runnable demonstrations
tests/            Unit and integration tests
docs/             Architecture and security notes
benchmarks/       Reproducible local dispatch benchmark
```

## Current limitations / next engineering milestones

MeshWeaver is not production-ready. Task history is in-memory, not durable. It does not guarantee exactly-once execution, and it cannot safely recover arbitrary side-effecting tasks after a worker crash. DHT support is Kademlia-inspired, not a complete production DHT: routing-table refresh/eviction, storage TTL, durable replication and stronger convergence are still needed. TCP links and the optional API are unauthenticated and unencrypted. There is no container/process sandbox, per-peer quota, or robust distributed cancellation yet. See [Architecture](docs/ARCHITECTURE.md) and [Security](docs/SECURITY.md).

## License

Add the license required by your internship/project submission before publishing or distributing the package.
