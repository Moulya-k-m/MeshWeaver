# MeshWeaver — Lightweight P2P Async Task Broker

**An asynchronous peer-to-peer Python task execution framework, Kademlia-inspired discovery mesh, and real-time monitoring suite.**

---

## 1. Project Introduction

MeshWeaver is a lightweight, decentralized peer-to-peer (P2P) distributed task execution system built in Python using `asyncio` TCP networking. Nodes self-organize through a Kademlia-inspired Distributed Hash Table (DHT), exchange live CPU/RAM/capacity telemetry, schedule tasks onto the healthiest and least-loaded peer, and expose an optional FastAPI control plane and Streamlit monitoring dashboard.

## 2. Problem Statement

Traditional distributed task queues (such as Celery or RQ) rely on centralized message brokers (Redis, RabbitMQ) and external databases, creating single points of failure and heavy infrastructure overhead for lightweight clusters, edge workloads, and educational distributed-systems environments. Conversely, naive P2P prototypes often suffer from unguarded pickle deserialization, blocking event loops, stale worker metrics, hung tasks after worker crashes, and lack of observability.

## 3. Objectives

- Build a **brokerless P2P task execution mesh** using Python `asyncio` TCP sockets and JSON framing.
- Implement **decentralized peer discovery and key/value storage** via a Kademlia-inspired DHT with XOR routing buckets, LRU eviction, TTL expiration, and replication.
- Provide **resource-aware, capability-aware, explainable scheduling** based on fresh CPU, RAM, active task capacity, and measured RTT latency.
- Guarantee **complete task lifecycle tracking** (`pending -> scheduled -> running -> completed | failed | timed_out | cancelled`) with retries, timeouts, cancellation, and idempotency keys.
- Enforce **practical wire security** (no pickle/cloudpickle, strict 1 MiB message bounds, UTF-8/NaN rejection, optional HMAC-SHA256 node authentication, optional API key, rate limiting).
- Deliver **real-time observability** through a FastAPI control plane and a live Streamlit monitoring dashboard.

## 4. System Architecture

```mermaid
flowchart TB
    User["Caller / CLI / Streamlit Dashboard"] --> API["FastAPI Control Plane (meshweaver.api)"]
    API --> Node["MeshNode Public API (meshweaver.node)"]
    Node --> TaskMgr["TaskManager (Lifecycle, Idempotency, Metrics)"]
    Node --> Sched["Scheduler (CPU/RAM, Capacity, Capabilities, Explain)"]
    Node --> DHT["DHT & RoutingTable (256-bit XOR, TTL, Replication)"]
    Node --> Proto["Wire Protocol & Framing (JSON, 1 MiB Limit, Optional HMAC)"]
    Proto --> TCP["Asyncio TCP Server / MeshClient"]
    TCP <--> Peers["Remote MeshWeaver Peer Nodes"]
    Node --> Res["ResourceMonitor (psutil CPU/RAM/RSS)"]
    Node --> Reg["PeerRegistry (Health, Latency, Capabilities)"]
```

### Task Lifecycle State Machine

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> scheduled: Peer or local fallback selected
    pending --> running: Direct execution
    pending --> cancelled: cancel_task()
    pending --> failed: Validation error
    scheduled --> running: Dispatched to executor
    scheduled --> cancelled: cancel_task()
    scheduled --> failed: Dispatch error
    running --> completed: Result returned
    running --> failed: Execution / retry exhausted
    running --> timed_out: Timeout exceeded
    running --> cancelled: cancel_task()
```

## 5. Technology Stack

- **Core Runtime:** Python 3.10+ (`asyncio`, `hashlib`, `hmac`, `json`, `uuid`, `dataclasses`)
- **System Telemetry:** `psutil` (CPU utilization, virtual memory, process RSS)
- **Control Plane (Optional):** `fastapi`, `uvicorn`, `pydantic`
- **Monitoring UI (Optional):** `streamlit`, `pandas`, `requests`
- **Testing:** `pytest`, `pytest-asyncio`

## 6. Module Descriptions

| Module | Purpose |
| :--- | :--- |
| `meshweaver/identity.py` | Unique 32-char hex or custom `NodeIdentity` management. |
| `meshweaver/peer.py` | `Peer`, `PeerHealth`, and `PeerRegistry` tracking connectivity, RTT latency, failures, and capabilities. |
| `meshweaver/serialization.py` | Safe JSON-only `serialize`/`deserialize` enforcing UTF-8, finite numbers, and 1 MiB ceiling. |
| `meshweaver/protocol.py` | Versioned newline-framed messages, bounded line reader, and optional HMAC-SHA256 signing. |
| `meshweaver/client.py` | Async TCP `MeshClient` with timeouts, bounded reads, context-manager support, and cleanup. |
| `meshweaver/dht.py` | 256-bit SHA-256 Kademlia `RoutingTable` + `DHT` (iterative `find_node`, `find_value`, LRU eviction, TTL, bucket refresh, replication). |
| `meshweaver/resources.py` | `ResourceMonitor` collecting CPU %, memory %, core count, available RAM, process RSS, and uptime. |
| `meshweaver/scheduler.py` | `Scheduler` supporting `least_cpu` and `weighted` strategies, TTL freshness, capacity limits, capability matching, and `explain_selection()`. |
| `meshweaver/tasks.py` | `TaskManager`, `TaskRecord`, `TaskPriority`, and `RetryPolicy` with idempotency index and latency percentiles. |
| `meshweaver/node.py` | `MeshNode` orchestrating TCP server, heartbeat monitoring, resource broadcasts, task routing, cancellation, and graceful shutdown. |
| `meshweaver/api.py` & `api_server.py` | FastAPI control plane (`/status`, `/peers`, `/tasks`, `/metrics`, `/topology`, `/dht`, `/scheduler/explain`) and launcher. |
| `meshweaver/dashboard.py` | Multi-tab Streamlit dashboard with real-time KPIs, utilization charts, SVG network topology, task cancellation, and scheduler preview. |
| `meshweaver/cli.py` | `meshweaver` CLI (`start`, `status`, `submit`). |

## 7. Installation

```bash
cd MeshWeaver-Complete
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -e ".[test,dashboard]"
```

For core runtime and tests only:

```bash
pip install -e ".[test]"
```

## 8. Configuration

MeshWeaver nodes can be configured via constructor arguments, CLI flags, or environment variables:

- `MESHWEAVER_API`: Default Control API URL used by the dashboard (`http://127.0.0.1:8000`).
- `MESHWEAVER_API_KEY`: Optional shared API key enforced via `X-API-Key` on Control API requests.
- `--auth-token`: Optional shared cluster HMAC-SHA256 secret for peer-to-peer wire messages.
- `--capabilities`: Comma-separated worker capability tags (e.g., `math,fast,gpu`).
- `--max-tasks`: Maximum concurrent task executions per worker (default `8`).

## 9. Running Individual Nodes

Start a standalone node via CLI (`meshweaver`, or `python -m meshweaver.cli` if the Scripts folder is not on `PATH`):

```bash
python -m meshweaver.cli start --host 127.0.0.1 --port 8888 --node-id worker-1 --capabilities math,cpu --max-tasks 8
```

Or start a node with the FastAPI Control API and sample registered tasks:

```bash
python -m meshweaver.api_server --host 127.0.0.1 --port 8888 --node-id coordinator --api-host 127.0.0.1 --api-port 8000 --register-demo-tasks
```

## 10. Running Multiple Nodes

Terminal 1 (Coordinator + Control API):

```bash
python -m meshweaver.api_server --host 127.0.0.1 --port 8888 --node-id coordinator --api-port 8000 --register-demo-tasks
```

Terminal 2 (Worker 1 joining coordinator):

```bash
python -m meshweaver.api_server --host 127.0.0.1 --port 8889 --node-id worker-1 --bootstrap-host 127.0.0.1 --bootstrap-port 8888 --bootstrap-id coordinator --api-port 8001 --capabilities math,fast --register-demo-tasks
```

Terminal 3 (Worker 2 joining coordinator):

```bash
python -m meshweaver.api_server --host 127.0.0.1 --port 8890 --node-id worker-2 --bootstrap-host 127.0.0.1 --bootstrap-port 8888 --bootstrap-id coordinator --api-port 8002 --capabilities analytics --register-demo-tasks
```

Or run the self-contained 4-node cluster demonstration in a single terminal:

```bash
python examples/multi_node_cluster_demo.py
```

## 11. Task Execution Demonstration

Run the registered task demonstration:

```bash
python examples/registered_task_demo.py
```

Or submit via Python API:

```python
import asyncio
from meshweaver import MeshNode, RetryPolicy, TaskPriority

def square_sum(*values):
    return sum(v * v for v in values)

async def main():
    worker = MeshNode(port=0, node_id="worker-1", capabilities=["math"])
    client = MeshNode(port=0, node_id="client")
    worker.register_task("square_sum", square_sum)

    await worker.start()
    await client.start()
    try:
        await client.join_network("127.0.0.1", worker.port, "worker-1")
        result = await client.submit_task(
            "square_sum",
            [3, 4, 5],
            priority=TaskPriority.HIGH,
            idempotency_key="demo-001",
            required_capabilities=["math"],
            retry_policy=RetryPolicy(max_retries=3),
        )
        print("Result:", result)
        print("Client record:", client.list_tasks()[0])
    finally:
        await client.stop()
        await worker.stop()

asyncio.run(main())
```

## 12. Monitoring Dashboard

Launch the Streamlit monitoring interface after starting `meshweaver.api_server`:

```bash
python -m streamlit run meshweaver/dashboard.py
```

The dashboard displays live KPIs, peer health/latency tables, worker CPU/RAM charts, an interactive SVG network topology graph, DHT routing/storage telemetry, task history with status filtering and cancellation controls, failure diagnostics, and a live scheduler explanation preview.

## 13. API Documentation

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Node liveness and ID |
| `GET` | `/status` | Full node status, resources, capabilities, task metrics, and DHT stats |
| `GET` | `/peers` | Detailed list of peers with health (`online`/`degraded`/`offline`), latency, CPU/RAM, and capabilities |
| `POST` | `/peers` | Dynamically join a peer (`{"host", "port", "node_id"}`) |
| `GET` | `/tasks` | Task history (supports `?status=...&limit=...`) |
| `GET` | `/tasks/{task_id}` | Single task record including diagnostics and latency |
| `POST` | `/tasks` | Submit a task (`operation`, `args`, `timeout`, `retries`, `priority`, `idempotency_key`, `required_capabilities`, `strategy`) |
| `POST` | `/tasks/{task_id}/cancel` | Cancel an active task locally or on its remote executor |
| `GET` | `/metrics` | Aggregated task success rate, latency percentiles (avg/p50/p95), and peer counts |
| `GET` | `/topology` | Graph nodes and edges with health status and RTT latency |
| `GET` | `/dht` | Routing table bucket count, peer count, and stored key count |
| `GET` | `/scheduler/explain` | Live breakdown of eligible vs excluded peers and scoring rationale |

## 14. Testing Instructions

```bash
python -m pytest -v
```

Current test suite: **112 tests** covering identity, peer registry, serialization limits, wire protocol, HMAC auth, DHT routing/LRU eviction/TTL/replication, scheduler freshness/capacity/capabilities, multi-node discovery, concurrent execution, worker failure retries, timeouts, cancellation, idempotency, Control API endpoints, and dashboard topology SVG generation.

## 15. Benchmark Results

Measured on a Windows machine (loopback `127.0.0.1`) via `python benchmarks/benchmark_local.py`:

| Scenario | Runs | Total (ms) | Throughput (ops/sec) | Mean (ms) | Median (ms) | P95 (ms) | Min (ms) | Max (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Local Sequential (`submit_task`) | 100 | 19.72 | 5,071.28 | 0.197 | 0.122 | 0.291 | 0.088 | 5.551 |
| Remote Sequential (`route_task`, 1 worker) | 100 | 92.67 | 1,079.14 | 0.926 | 0.879 | 1.362 | 0.65 | 1.524 |
| Concurrent (1 worker, max 32) | 90 | 56.08 | 1,604.94 | 28.288 | 22.797 | 53.462 | 17.53 | 55.496 |
| Concurrent (3 workers, max 32 each) | 90 | 107.16 | 839.90 | 85.339 | 86.161 | 105.44 | 59.54 | 106.231 |

*Distribution & observations:* In the 1-worker concurrent test, `32` tasks ran on the worker and `58` fell back locally to the coordinator (coordinator CPU `69%`, memory `94%`). In the 3-worker test, MeshWeaver distributed all `90` tasks across the three workers (`Worker 1`: `32`, `Worker 2`: `26`, `Worker 3`: `32`; coordinator CPU `67.3%`, memory `94%`), but throughput decreased (`839.90` vs `1,604.94 ops/sec`) rather than scaling linearly—likely influenced by high host resource utilization (`94%` memory, `67.3%` CPU) and per-task TCP/scheduling overhead dominating trivial arithmetic execution on a single machine. See [docs/BENCHMARKS.md](docs/BENCHMARKS.md) for the full comparison table and analysis.

## 16. Limitations

- **Unencrypted TCP transport:** Traffic is plaintext JSON (optionally HMAC-SHA256 authenticated when `auth_token` is configured). Use TLS termination/VPN for untrusted networks.
- **In-memory state:** Task history, idempotency cache, and DHT storage live in memory and do not survive node restarts.
- **At-most-once / retry semantics:** Network errors retry across alternate peers and workers cache recent `task_id` / `idempotency_key` results in memory, but MeshWeaver does not provide durable distributed exactly-once guarantees for arbitrary side-effecting tasks.
- **Priority metadata vs. queuing:** `TaskPriority` (1–4) is recorded in `TaskRecord`, sent in task payloads, and exposed in the Control API/dashboard, while worker concurrency limits use an `asyncio.Semaphore` rather than a preemptive priority queue.
- **No OS/container sandbox:** Registered tasks run in the worker process/thread pool; only register trusted functions.

## 17. Future Enhancements

- Mutual TLS (mTLS) transport encryption and per-node asymmetric certificates.
- Optional SQLite/WAL persistence for task history and DHT records.
- Process/container worker sandboxing with CPU/memory cgroup isolation.
- Streaming task output / WebSocket dashboard push updates.
- Multi-host Docker Compose and CI test matrix.
