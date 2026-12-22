# MeshWeaver Development Log

## Baseline received — 13 December 2026

- Reviewed the uploaded `Moulya` branch archive.
- Baseline test run: **79 passed** before modifications.
- Existing implementation included asyncio TCP communication, JSON messages, peer registry, DHT-style routing/storage, CPU/RAM monitoring, least-load scheduling, heartbeat checks, arithmetic task routing, examples and tests.
- Identified scope gaps: no public task lifecycle API, no installable package metadata/CLI, no optional monitoring control plane, stale scheduler metrics were still eligible, and the DHT lookup/discovery was shallow.

## Completion pass — 13 December 2026

- Added a public package export surface and version metadata.
- Added `TaskManager` / `TaskRecord` with explicit lifecycle states and bounded in-memory history.
- Added `MeshNode.register_task`, `submit_task`, `get_task`, `list_tasks`, and `get_status`.
- Kept execution constrained to built-in operations or explicitly registered local functions; no arbitrary source execution or pickle/cloudpickle deserialization.
- Added versioned JSON protocol envelopes and a 1 MiB message limit.
- Switched DHT node identifiers to SHA-256 / 256 bits, matching the 256 routing buckets.
- Added bounded iterative peer discovery and bounded multi-peer value lookup.
- Added scheduler metric timestamps, stale-metric rejection, active-task metadata and CPU/RAM constraints.
- Added packaging (`pyproject.toml`), CLI, optional FastAPI control API, Streamlit dashboard, docs, examples, and benchmark script.
- Added regression tests for task lifecycle, message limits, protocol version, scheduler freshness and resource constraints.
- Baseline after this pass: **92 passed**.

## Complete Engineering Overhaul — 21 December 2026

### Bugs Fixed
- **Ephemeral `port=0` advertisement bug (`node.py`):** `MeshNode.start()` now updates `self.port` to the OS-assigned socket port so `join_network()` and `broadcast_resource_update()` advertise reachable endpoints.
- **Event-loop blocking on worker execution (`node.py`):** Worker task execution now runs sync callables via `asyncio.to_thread` and awaits coroutine callables directly, preventing heartbeats and incoming connections from stalling.
- **Remote executor & worker history tracking (`node.py`):** `submit_task()` now records the actual remote `executor`, `execution_mode`, `attempts`, and scheduler `diagnostics`; remote workers also record received tasks in their own `TaskManager`.
- **Silent local fallback masking peer failures (`node.py`):** `route_task()` no longer emits `"No available peers"` after peers were already contacted and failed; local fallback now applies strictly when zero eligible peers existed.
- **StreamReader 64 KiB vs 1 MiB mismatch (`node.py`, `client.py`, `dht.py`, `protocol.py`):** Configured `limit=MAX_MESSAGE_BYTES + 1024` and `read_bounded_line()`, and returned structured `"error"` envelopes on invalid UTF-8, `NaN`, malformed JSON, or oversized payloads instead of leaving callers hanging.
- **Graceful departure & background cleanup (`node.py`):** `stop()` sends best-effort `peer_leave` notifications, cancels active running tasks and background maintenance loops, closes the server, and awaits client handler cleanup.

### Features & Architecture Improvements
- **Distributed Task Execution:** Added true local & remote `cancel_task()`, worker-side timeout enforcement, `TaskPriority`, configurable `RetryPolicy` with exponential backoff, and `idempotency_key` deduplication (plus worker-side duplicate-delivery result caching).
- **Advanced P2P Networking:** Symmetric resource snapshots in `resource_update` acks, RTT latency tracking in `PeerRegistry` (`online` / `degraded` / `offline`), automatic bootstrap reconnection when all peers go offline, and immediate `peer_leave` handling.
- **DHT Hardening:** Extracted iterative alpha-3 `find_node()`, added ping-verified LRU eviction (`add_or_refresh_peer`), bucket refresh (`refresh_stale_buckets`), TTL storage expiration (`cleanup_expired`), bounded replication factor, republishing, and `get_stats()`.
- **Intelligent Scheduling:** Added `max_concurrent_tasks` saturation filtering, worker `capabilities` / `registered_tasks` matching, `weighted` scoring strategy, and `explain_selection()` diagnostics.
- **Security Hardening:** Strict JSON (`allow_nan=False`), `register_task` rejection of private/dunder names, optional HMAC-SHA256 `auth_token` wire signing, per-IP rate limiting, bounded connection semaphore, and optional `X-API-Key` Control API authentication.
- **Control API, CLI, & Dashboard:** Expanded `api.py` (`/peers`, `/metrics`, `/topology`, `/dht`, `/tasks/{id}/cancel`, `/scheduler/explain`), `cli.py` (`start`, `status`, `submit`), and upgraded `dashboard.py` into a multi-tab monitoring UI with SVG network topology and live charts.

### Verification
- Full `pytest` suite: **112 passed**.
- Ran `benchmarks/benchmark_local.py`, `examples/registered_task_demo.py`, and `examples/multi_node_cluster_demo.py`.
