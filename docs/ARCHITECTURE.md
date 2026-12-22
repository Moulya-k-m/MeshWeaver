# MeshWeaver Architecture

MeshWeaver is organized into five cohesive layers: Wire Transport & Security, P2P Membership & DHT, Resource & Health Monitoring, Scheduling & Task Lifecycle, and the Optional Control Plane.

## High-Level Architecture

```mermaid
flowchart LR
    subgraph Control["Control Plane (Optional)"]
        CLI["meshweaver CLI"]
        API["FastAPI Control API"]
        UI["Streamlit Dashboard"]
    end

    subgraph Core["MeshNode Core"]
        TM["TaskManager & Idempotency"]
        SCH["Resource & Capability Scheduler"]
        EXEC["Async / ThreadPool Task Executor"]
    end

    subgraph Mesh["P2P Networking & Discovery"]
        DHT["Kademlia-Inspired DHT (256-bit XOR)"]
        REG["PeerRegistry & Health Monitor"]
        PROTO["Versioned JSON + 1 MiB Framing + Optional HMAC"]
    end

    UI --> API
    CLI --> API
    API --> Core
    Core --> Mesh
    PROTO <-->|"Asyncio TCP"| Remote["Peer MeshNodes"]
```

## Runtime Execution & Discovery Flow

```mermaid
sequenceDiagram
    participant C as Coordinator Node
    participant B as Bootstrap Node
    participant W as Worker Node

    W->>B: find_node (joining_peer=W)
    B-->>W: find_node_response (closest peers)
    W->>B: resource_update (CPU, RAM, capabilities, max_tasks)
    B-->>W: ack (B's resource snapshot)
    Note over C,W: Periodic heartbeat pings measure RTT & detect failures
    C->>C: scheduler.explain_selection() -> chooses W
    C->>W: task (task_id, operation, args, timeout, idempotency_key)
    W->>W: Run in asyncio.to_thread / await coroutine
    W-->>C: result (status=success, result=...)
```

## Key Design Decisions

1. **Non-blocking Execution:** Sync registered tasks run via `asyncio.to_thread` and async registered tasks are awaited directly, ensuring heartbeats, DHT lookups, and cancellations are never blocked by compute tasks.
2. **Symmetric Load Exchange:** `resource_update` acknowledgements carry the responder's own resource snapshot, giving newly joined nodes immediate scheduling visibility in one round-trip.
3. **Graceful Departure (`peer_leave`):** Stopping a node notifies online peers immediately so they mark it offline without waiting for missed heartbeats.
4. **Honest Failure Semantics:** Local fallback in `submit_task` only triggers when zero schedulable peers exist. If contacted peers fail or time out after retries, MeshWeaver surfaces the failure rather than masking it.
5. **256-bit SHA-256 Kademlia Table:** Routing buckets use 256-bit XOR distance with MRU ordering, ping-verified LRU eviction on full buckets, periodic bucket refresh, TTL key expiration, and bounded replication.

## Known Architectural Boundaries

- TCP newline-delimited JSON transport (not UDP/QUIC).
- In-memory task history and DHT storage (non-durable across restarts).
- No TLS encryption or OS-level process sandboxing yet; see [SECURITY.md](SECURITY.md).
