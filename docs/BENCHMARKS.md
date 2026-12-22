# MeshWeaver Performance Benchmarks

All benchmarks are reproducible by running:

```bash
python benchmarks/benchmark_local.py
```

## Test Environment

- **Host OS:** Windows (loopback `127.0.0.1`)
- **Workload:** Arithmetic tasks (`add` / `multiply`) over `asyncio` TCP with JSON framing

## Measured Results

| Scenario | Runs | Total Time (ms) | Throughput (ops/sec) | Mean (ms) | Median (ms) | P95 (ms) | Min (ms) | Max (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Local Sequential (`submit_task`) | 100 | 19.72 | 5,071.28 | 0.197 | 0.122 | 0.291 | 0.088 | 5.551 |
| Remote Sequential (`route_task`, 1 worker) | 100 | 92.67 | 1,079.14 | 0.926 | 0.879 | 1.362 | 0.65 | 1.524 |
| Concurrent (1 worker, `max_concurrent_tasks=32`) | 90 | 56.08 | 1,604.94 | 28.288 | 22.797 | 53.462 | 17.53 | 55.496 |
| Concurrent (3 workers, `max_concurrent_tasks=32` each) | 90 | 107.16 | 839.90 | 85.339 | 86.161 | 105.44 | 59.54 | 106.231 |

### Multi-Worker Distribution & Coordinator Resource Utilization

| Concurrent Scenario | Total Tasks | Task Distribution | Coordinator CPU | Coordinator Memory |
| :--- | :---: | :--- | :---: | :---: |
| Concurrent (1 Worker) | 90 | `coordinator`: 58, `worker`: 32 | 69% | 94% |
| Concurrent (3 Workers) | 90 | `Worker 1`: 32, `Worker 2`: 26, `Worker 3`: 32 (`coordinator`: 0) | 67.3% | 94% |

## Analysis

- **Local vs. Remote RPC Overhead:** Sequential local execution averaged `0.197 ms` (`5,071.28 ops/sec`), whereas sequential remote execution averaged `0.926 ms` (`1,079.14 ops/sec`), reflecting TCP connection establishment, JSON serialization/deserialization, and loopback socket framing overhead.
- **Task Distribution vs. Throughput Across 1 vs. 3 Workers:** In the 1-worker concurrent run, the single worker accepted `32` concurrent tasks up to its capacity limit while the remaining `58` tasks fell back to local execution on the coordinator (`1,604.94 ops/sec`). In the 3-worker concurrent run, MeshWeaver distributed all `90` tasks across all three workers (`32`, `26`, `32`) with zero coordinator fallback, but throughput dropped to `839.90 ops/sec` (`107.16 ms` total time).
- **Possible Factors (Not Proven Causes):** Adding workers did **not** improve throughput or yield linear scalability in this trivial arithmetic microbenchmark on a single host. Possible contributing factors include:
  - **Coordinator CPU and memory pressure:** All nodes ran inside one Python process / single machine where coordinator CPU was `67.3%`–`69%` and system memory utilization was `94%`.
  - **Networking and scheduling overhead:** Dispatching all `90` tasks remotely rather than executing `58` in-process incurs 90 separate loopback TCP connection setups, JSON encode/decode cycles, and scheduler evaluations (`explain_selection`), which outweigh the negligible cost of an `add`/`multiply` arithmetic operation.
