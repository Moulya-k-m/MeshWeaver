# MeshWeaver Architecture

MeshWeaver is split into a transport layer, peer/discovery layer, scheduling layer, task execution layer, and optional control plane.

```text
Python caller / CLI / Streamlit UI
              |
       FastAPI control plane (optional)
              |
        MeshNode public API
       /       |        \
   Protocol  Scheduler  TaskManager
      |          |          |
   TCP/JSON   Peer loads   Task lifecycle
      |          |
  PeerRegistry -- DHT routing table
      |
   Other MeshWeaver nodes
```

## Runtime flow

1. Each node starts an asyncio TCP server and advertises CPU/RAM snapshots.
2. Nodes join through a bootstrap peer. Bounded iterative `find_node` requests add returned peers to the local routing table.
3. A caller submits a named operation. The scheduler chooses an available peer from its latest known load snapshot.
4. The receiving node runs a built-in operation (`add`, `multiply`, `divide`) or a locally registered function with the same registered name.
5. A result/error response returns to the submitting node; its in-memory task history records the outcome.

## Important limitations

- The current transport is TCP with newline-delimited JSON, not UDP.
- The DHT is Kademlia-inspired and intentionally small. It does not yet implement full bucket refresh/eviction, TTL expiry, durable replication, or a production-grade lookup algorithm.
- Task history is in memory. A node restart loses it. The current retry mechanism retries communication failures; it does not provide exactly-once execution or safe automatic recovery of arbitrary side-effecting work.
- Function registration is by name on each participating node. MeshWeaver does not transfer or execute arbitrary Python source or pickled callables.
- The optional FastAPI control plane is unauthenticated. Keep it on localhost or put it behind a properly authenticated TLS reverse proxy.
- TCP traffic is not encrypted or authenticated in this release. Do not expose nodes to untrusted networks.
