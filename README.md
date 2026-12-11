# 🕸️ MeshWeaver

### Zero-Dependency P2P Async Task Broker

**A Decentralized Task Processing System Built with Python**

---

## 📌 Overview

**MeshWeaver** is a decentralized peer-to-peer asynchronous task broker developed using Python. It enables multiple independent nodes to discover one another, exchange resource information, distribute tasks, and execute workloads without relying on centralized message brokers such as Redis or RabbitMQ.

The project focuses on building a fault-aware distributed system that combines peer discovery, Kademlia-style routing, resource monitoring, intelligent scheduling, remote execution, execution tracking, authentication, and failure recovery.

By considering node reliability, available resources, execution performance, and current workload information, MeshWeaver aims to make intelligent task distribution decisions across participating nodes.

The system also incorporates persistent task tracking, duplicate submission protection, worker failure simulation, and network message replay protection to improve reliability and security.

## 🎯 Key Objectives

- Build decentralized communication between peer nodes.
- Implement peer discovery and Kademlia-style routing.
- Monitor CPU, RAM, and node workload.
- Exchange resource information through asynchronous gossip.
- Develop reliability-aware and load-aware task scheduling.
- Enable remote task execution with local fallback.
- Maintain persistent execution history and task analytics.
- Detect node failures and recover unfinished tasks.
- Implement timeout detection and bounded retry management.
- Improve task claim identification and safety.
- Prevent duplicate task submissions using idempotency keys.
- Persist idempotency results across node restarts.
- Simulate worker crashes and execution timeouts.
- Invalidate stale task claims during recovery.
- Track failure events and task-state summaries.
- Authenticate network messages using HMAC-SHA256.
- Prevent replayed TCP requests using unique message identifiers.
- Validate task processing through automated and network stress tests.

## 🏗️ System Architecture

MeshWeaver follows a peer-to-peer architecture in which nodes communicate and coordinate directly.

```mermaid
flowchart TD
    A[Peer Nodes] --> B[Peer Discovery]
    B --> C[Routing and Peer Management]
    C --> D[Resource Monitoring]
    D --> E[Resource Gossip]
    E --> F[Intelligent Scheduler]
    F --> G[Task Dispatcher]
    G --> H[Remote Execution]
    G --> I[Local Fallback]
    H --> J[Task Processing]
    I --> J
    J --> K[Execution Tracking]
    K --> L[Persistent History]
    L --> M[Task Analytics]
    L --> N[Node Reliability]
    N --> F

    O[Failure Detection] --> P[Task Recovery]
    P --> Q[Task Reassignment]
    Q --> G

    J --> R[Timeout Detection]
    R --> S[Retry Management]
    S --> T[Task Requeueing]
    T --> G

    U[Task Submission] --> V[Duplicate Execution Guard]
    V --> G
    V --> W[Persistent Idempotency Journal]
    W --> V

    X[Network Message] --> Y[HMAC Authentication]
    Y --> Z[Replay Protection]
    Z --> G
```

### How It Works

1. **Peer Discovery:** Nodes discover and establish communication with other peers.
2. **Routing:** Peer information is maintained using Kademlia-style routing.
3. **Resource Monitoring:** Each node monitors CPU, RAM, and active workload.
4. **Resource Gossip:** Nodes exchange resource reports asynchronously.
5. **Intelligent Scheduling:** The scheduler evaluates reliability, resources, execution performance, and current workload.
6. **Task Dispatch:** Tasks are assigned to eligible remote nodes or handled through local execution.
7. **Execution Tracking:** Task submissions, assignments, completions, and failures are recorded.
8. **Reliability Analysis:** Historical execution data helps evaluate node reliability.
9. **Failure Recovery:** Unfinished tasks from failed nodes can be requeued and reassigned within configured retry limits.
10. **Timeout Management:** Tasks exceeding their execution timeout can be requeued when retry limits permit.
11. **Claim Safety:** Unique claim identifiers distinguish individual task claims.
12. **Duplicate Submission Protection:** Repeated requests carrying the same idempotency key reuse the cached acceptance response.
13. **Persistent Cache Recovery:** Previously accepted responses are restored from a JSONL journal after a node restart.
14. **Worker Failure Simulation:** Simulated worker crashes trigger recovery of unfinished tasks.
15. **Security:** Signed messages are authenticated using HMAC-SHA256 and unique message identifiers.
16. **Replay Protection:** Previously received TCP message IDs are rejected before request execution.
17. **Stress Testing:** Concurrent workers and real TCP connections validate task processing and network communication.

## ✨ Key Features

| Feature | Description |
|---|---|
| Peer-to-Peer Communication | Decentralized communication using UDP and TCP |
| Peer Discovery | Bootstrap-based discovery of available nodes |
| Kademlia-Style Routing | Node identification, routing tables, and FIND_NODE lookup |
| Resource Monitoring | CPU, RAM, and active-task monitoring |
| Resource Gossip | Asynchronous exchange of resource information |
| HMAC Authentication | SHA-256-based network message authentication |
| Replay Protection | Rejects previously received signed TCP messages |
| Failure Detection | Identification and cleanup of unavailable peers |
| Reliability-Aware Scheduling | Node selection using historical reliability and resource information |
| Load-Aware Scheduling | Workload-based adjustment of scheduling scores |
| Remote Task Execution | Dispatch and execution of tasks on remote nodes |
| Local Fallback | Local execution when no eligible remote node is available |
| Execution Tracking | Persistent records of task execution events |
| Task Analytics | Analysis of execution history and performance |
| Node Reliability | Classification of nodes based on historical success rates |
| Bounded Task Recovery | Requeueing unfinished tasks with retry limit enforcement |
| Task Timeout Detection | Identification of tasks exceeding configured execution time |
| Automatic Task Requeueing | Requeueing eligible timed-out tasks |
| Task Claim Identification | UUID-based identifiers for individual task claims |
| Claim Safety | Validation of task ownership and claim identity |
| Duplicate Submission Protection | Idempotency-based caching of successful task acceptance responses |
| Concurrent Duplicate Handling | Asynchronous locking to prevent repeated submissions with the same key |
| Persistent Idempotency Cache | JSONL-based storage and restoration of accepted responses across node restarts |
| Worker Failure Simulation | Simulates worker crashes and invokes existing recovery logic |
| Stale Claim Invalidation | Clears old claim identifiers when running tasks are recovered |
| Failure Reporting | Tracks failure events and summarizes task states |

## 🧠 Intelligent Scheduling

MeshWeaver uses reliability-aware scheduling to select suitable nodes for task execution.

The scheduler considers:

- **Node Reliability:** Historical task success rate.
- **CPU Availability:** Available processing capacity.
- **RAM Availability:** Available memory.
- **Execution Performance:** Historical execution time.
- **Current Workload:** Number of active tasks reported by a node.

### Reliability-Aware Scheduling – Day 19

The scheduler uses weighted scoring based on node reliability, CPU availability, RAM availability, and execution performance.

### Load-Aware Scheduling – Day 23

The load-aware scheduling enhancement introduces a workload penalty.

```text
Load Penalty = min(Active Tasks × 2, 30)

Final Score = Base Score - Load Penalty
```

This helps prevent repeatedly selecting a highly ranked node when it is already handling several active tasks.

The workload penalty is configurable and capped so workload information influences scheduling without completely replacing reliability and resource-based decisions.

## 🛡️ Fault Tolerance and Recovery

Fault tolerance is an important part of MeshWeaver.

The system includes mechanisms to handle node failures and reduce the impact of interrupted task execution.

- Detects unavailable peers.
- Removes dead peers from eligible scheduling candidates.
- Supports local fallback when remote forwarding fails.
- Identifies tasks left in the RUNNING state on failed nodes.
- Requeues eligible unfinished tasks.
- Enforces configurable retry limits.
- Marks tasks as FAILED when retry limits are exhausted.
- Prevents completed tasks from being unnecessarily recovered.
- Supports reassignment of recovered tasks to another worker.
- Detects tasks that exceed their configured execution timeout.
- Requeues eligible timed-out tasks for another execution attempt.
- Introduces unique identifiers for task claims.
- Supports claim-related safety checks.
- Restores previously cached task acceptance responses after node restarts.
- Simulates worker crashes and validates recovery behavior.

These mechanisms help improve task continuity in a distributed environment.

## ⚡ Day 24 – Multi-Worker Stress Testing

Day 24 focuses on validating high-volume task processing, worker distribution, and task recovery.

The stress-testing module uses the existing MeshWeaver `TaskStore` and processes tasks concurrently using multiple in-process workers.

### Stress Test Configuration

| Parameter | Value |
|---|---:|
| Tasks submitted | 200 |
| Worker nodes | 4 |
| Tasks per worker | 50 |
| Total tasks completed | 200 |

### Verified Results

| Metric | Result |
|---|---:|
| Task completion | 200/200 |
| Node 1 distribution | 50 |
| Node 2 distribution | 50 |
| Node 3 distribution | 50 |
| Node 4 distribution | 50 |
| Execution time | 0.1125 seconds |
| Throughput | 1,777.32 tasks/second |

**Day 24 test result: 4/4 tests passed.**

*Note: This is an in-process concurrent-worker stress test using TaskStore. It is not a multi-machine network benchmark.*

## ⏱️ Day 25 – Distributed Task Timeout and Retry Management

Day 25 introduces timeout handling for distributed task execution, preventing tasks from remaining in the RUNNING state indefinitely.

### Key Implementations

- **Timeout Detection:** Identifies tasks that exceed their allowed execution time.
- **Automatic Requeueing:** Moves eligible timed-out tasks back to the pending queue.
- **Worker Reassignment:** Allows another available worker to claim the requeued task.
- **Retry Management:** Enforces maximum retry limits to prevent infinite execution attempts.
- **Completion Protection:** Ensures completed tasks are not unnecessarily requeued.
- **Timeout Validation:** Rejects invalid timeout configurations.

### Workflow

1. A worker claims a task and begins execution.
2. The task remains in the RUNNING state during execution.
3. If execution exceeds the configured timeout, it is identified as timed out.
4. The task is requeued if another attempt is permitted.
5. Another worker can claim the requeued task.
6. The maximum retry limit prevents endless retries.

**Day 25 test result: 6/6 tests passed.**

## 🌐 Day 26 – Multi-Process Network Stress Testing

Day 26 introduces real TCP network stress testing across independently running MeshWeaver node processes.

Unlike Day 24, which validates concurrent task processing inside one Python process, Day 26 tests actual network communication between multiple node processes.

### Implementation

The `NetworkStressTest` module:

- Establishes TCP connections to configured MeshWeaver nodes.
- Sends authenticated HELLO requests.
- Receives and verifies signed HELLO_ACK responses.
- Supports configurable requests per node.
- Limits simultaneous connections using an asynchronous semaphore.
- Records successful and failed requests.
- Measures response times and total execution duration.
- Calculates success rate and request throughput.
- Handles unavailable nodes and connection timeouts.

### Network Stress Test Configuration

| Parameter | Value |
|---|---:|
| Node processes | 10 |
| TCP ports | 8001–8010 |
| Requests per node | 100 |
| Total requests | 1,000 |
| Maximum concurrency | 50 |
| Request timeout | 5 seconds |

### Verified Network Results

| Metric | Result |
|---|---:|
| Total requests | 1,000 |
| Successful requests | 1,000 |
| Failed requests | 0 |
| Success rate | 100% |
| Average response time | 26.16 ms |
| Total duration | 0.633 seconds |
| Throughput | 1,580.67 requests/second |

**Day 26 test result: 9/9 tests passed.**

*Note: These results represent authenticated TCP HELLO/HELLO_ACK request-response throughput across ten local node processes. They do not represent remote multi-machine task-execution throughput.*

### Run the Network Stress Test

Start ten MeshWeaver node processes on ports 8001–8010, then execute:

```powershell
python day26_wk5/run_network_stress.py
```

## 🔐 Day 27 – Task Claim Safety

Day 27 introduces task claim identification and claim-related safety improvements to the asynchronous task-processing system.

### Key Implementations

- **Unique Claim Identification:** Introduces a `claim_id` field in the Task model.
- **UUID Generation:** Generates a unique identifier when a worker claims a task.
- **TaskStore Integration:** Integrates claim identification into the existing asynchronous task-claiming workflow.
- **Claim Validation:** Validates task ownership and claim identity during completion and failure operations.
- **Lifecycle Management:** Clears claim information when a task reaches a terminal state.
- **Automated Validation:** Includes dedicated tests for claim safety.

When a worker claims a pending task, a UUID is generated:

```python
task.claim_id = str(uuid.uuid4())
```

The claim safety mechanism checks that:

- The task exists.
- The task is currently RUNNING.
- The worker matches the assigned worker.
- The supplied claim ID matches the active claim.

### Day 27 Implementation Files

```text
day27_wk5/
├── __init__.py
├── claim_safety.py
├── test_claim_safety.py
└── README.md
```

**Day 27 test coverage:** Five dedicated claim safety tests.

## ♻️ Day 28 – Node Failure Recovery

Day 28 introduces a dedicated node failure recovery component to improve task continuity when a peer node becomes unavailable.

### Key Implementations

- **Node Failure Detection:** Responds to peer state changes indicating that a node has become DEAD.
- **Task Recovery:** Identifies unfinished tasks associated with the failed node.
- **Task Requeueing:** Requeues eligible tasks for further processing.
- **Recovery Tracking:** Maintains recovery information through a dedicated recovery component.
- **Existing Store Integration:** Uses the existing TaskStore recovery functionality.
- **Automated Testing:** Includes dedicated tests for node recovery behavior.

### Recovery Workflow

1. A peer becomes unavailable and is marked DEAD.
2. The recovery component identifies the affected node.
3. Unfinished tasks assigned to that node are considered for recovery.
4. Eligible tasks are returned to the pending queue.
5. Available workers can claim and execute the recovered tasks.
6. Retry restrictions continue to govern task execution attempts.

### Day 28 Implementation Files

```text
day28_wk5/
├── __init__.py
├── node_recovery.py
├── test_node_recovery.py
└── README.md
```

## 🔁 Day 29 – Duplicate Execution Prevention

Day 29 introduces idempotency-based duplicate submission protection to prevent repeated task submission requests from creating multiple accepted tasks.

The implementation uses a dedicated `DuplicateExecutionGuard` and integrates it into the node request-handling flow and remote task submission process.

### Key Implementations

- **Idempotency Keys:** Uses unique request IDs to identify task submission requests.
- **Duplicate Detection:** Checks whether a successful response already exists for the same idempotency key.
- **Response Caching:** Stores successful TASK_ACCEPTED responses.
- **Concurrent Request Protection:** Uses asynchronous locks to coordinate requests sharing the same key.
- **Retry Support:** Does not cache failed or rejected submission responses.
- **Remote Executor Integration:** Generates a UUID-based request ID for each new task submission.
- **Request Propagation:** Passes the request ID when forwarding tasks to another peer.
- **Forwarded Task Protection:** Uses the task ID as a fallback idempotency key for forwarded requests without a request ID.

### Duplicate Submission Workflow

1. The RemoteExecutor generates a unique request ID.
2. The request ID is included in the SUBMIT_TASK message.
3. The receiving node checks the duplicate execution guard.
4. If the same key has already been accepted, the cached response is returned.
5. Otherwise, the submission operation is executed.
6. Successful acceptance responses are cached for subsequent duplicate requests.
7. The request ID is propagated when the task is forwarded to another peer.

### Implementation Files

```text
day29_wk5/
├── __init__.py
├── duplicate_guard.py
├── test_duplicate_guard.py
└── README.md
```

**Day 29 test result: 6/6 tests passed.**

## 💾 Day 30 – Persistent Idempotency Cache

Day 30 extends the Day 29 duplicate execution prevention mechanism by introducing persistent storage for idempotency results.

Previously, accepted responses were stored only in memory. If a node restarted, the duplicate execution guard lost its cached responses.

Day 30 addresses this limitation using a JSON Lines (JSONL) journal to store accepted responses and restore them when the node starts again.

### Key Implementations

- **Persistent Cache:** Stores successful task acceptance responses in a JSONL journal.
- **Journal Initialization:** Accepts a journal file path when initializing `DuplicateExecutionGuard`.
- **Cache Restoration:** Loads previously stored idempotency results during initialization.
- **Persistent Writes:** Appends accepted responses to the journal.
- **Data Integrity:** Flushes and synchronizes journal writes to disk.
- **Corrupted Entry Handling:** Skips malformed journal entries during recovery.
- **Rejected Response Protection:** Does not persist rejected or unsuccessful responses.
- **Concurrency Protection:** Retains asynchronous per-key locks to prevent concurrent duplicate submissions.
- **Node Integration:** Uses a node-specific journal file for persistent duplicate request storage.

### Persistent Cache Workflow

1. A task submission request arrives with an idempotency key.
2. The duplicate execution guard checks its in-memory cache.
3. If a matching accepted response exists, the cached response is returned.
4. Otherwise, the submission operation is executed.
5. If the response is `TASK_ACCEPTED`, it is written to the JSONL journal.
6. The response is stored in the in-memory cache.
7. When the node restarts, the journal is loaded and previously accepted responses are restored.
8. Repeated requests using the same idempotency key receive the previously stored acceptance response.

### Journal Storage

The node uses a separate journal file for duplicate request persistence:

```text
data/node_<tcp_port>_duplicate_requests.jsonl
```

### Day 30 Implementation Files

```text
day30_wk5/
├── __init__.py
├── README.md
└── test_persistent_cache.py
```

**Day 30 test result: 3/3 tests passed.**

*Note: Persistent idempotency caching improves duplicate submission handling across restarts. It does not by itself guarantee exactly-once task execution across all distributed failures.*

## 🚨 Day 31 – Worker Failure Simulation and Recovery

Day 31 adds a dedicated worker failure simulation component that brings together the existing node recovery and task timeout mechanisms.

It validates how unfinished work is handled when a worker crashes or a task exceeds its execution timeout.

### Key Implementations

- **Worker Crash Simulation:** Simulates a worker becoming unavailable and invokes the existing `NodeFailureRecovery` component.
- **Unfinished Task Recovery:** Requeues eligible RUNNING tasks assigned to the failed worker.
- **Execution Timeout Simulation:** Uses the existing `TaskStore.requeue_timed_out()` behavior with the configured timeout.
- **Worker Reassignment:** Allows another worker to claim a recovered task.
- **Stale Claim Invalidation:** Clears the previous `claim_id` when a task is recovered after a worker crash or execution timeout.
- **Retry-Limit Enforcement:** Tasks that have exhausted their retry allowance are marked FAILED.
- **Failure History:** Records simulated failure events and their recovery outcomes.
- **Task-State Reporting:** Reports total tasks and counts by PENDING, RUNNING, COMPLETED, and FAILED states.

### Recovery Workflow

1. A worker claims a task and receives a unique claim identifier.
2. A worker crash or execution timeout is simulated.
3. The existing recovery mechanism identifies eligible unfinished tasks.
4. The task's previous worker assignment, start time, and claim identifier are cleared.
5. If retries remain, the task returns to PENDING and can be claimed by another worker.
6. If the retry limit is exhausted, the task is marked FAILED.
7. The simulator records the failure event and makes a task-state report available.

### Day 31 Implementation Files

```text
day31_wk5/
├── __init__.py
├── worker_failure_simulator.py
├── test_worker_failure_simulator.py
└── README.md
```

The simulator reuses the existing Day 25 `TaskTimeoutManager` and Day 28 `NodeFailureRecovery` components rather than duplicating their recovery logic.

**Day 31 test result: 8/8 tests passed.**

## 🔐 Day 32 – Network Message Replay Protection

Day 32 introduces network message replay protection to strengthen the security of MeshWeaver's authenticated communication.

Although HMAC authentication verifies message integrity and authenticity, an attacker could potentially resend a previously captured, correctly signed message within its timestamp-validity window.

Day 32 addresses this limitation by assigning a unique message identifier to every signed transmission and tracking previously received identifiers.

### Key Implementations

**1. Unique Message Identification**

- Introduced UUID-based message identifiers in the existing signing mechanism.
- Every signed transmission receives a fresh `message_id`.
- Message identifiers are included in the HMAC calculation.
- Existing timestamp generation is retained.

**2. Message Verification**

- Validates the presence and format of the message identifier.
- Verifies the HMAC-SHA256 signature.
- Retains constant-time signature comparison using `hmac.compare_digest()`.
- Retains the existing 10-second message freshness window.
- Rejects messages with missing or invalid message identifiers.

**3. Replay Protection**

Introduced a dedicated `ReplayProtection` component.

- Maintains an in-memory collection of previously received message IDs.
- Rejects duplicate message identifiers.
- Uses a configurable expiration period.
- Removes expired identifiers through cleanup.
- Limits the cache to 10,000 entries.
- Uses thread-safe access to protect the replay cache.
- Rejects new identifiers when the cache reaches its configured capacity.

**4. Node Integration**

- Integrated replay protection into the existing `Node` class.
- Initializes a replay protection instance for each node.
- Checks incoming TCP messages after HMAC verification.
- Rejects previously registered message IDs before calling `handle_request()`.
- Preserves the existing Day 29 duplicate execution guard.

### Replay Protection Workflow

1. A node receives an incoming TCP message.
2. The message is verified using the existing HMAC authentication mechanism.
3. The message identifier is extracted.
4. The replay protection component checks whether the identifier has already been received.
5. If the identifier is new, it is registered and the request proceeds.
6. If the identifier already exists, the message is rejected.
7. The request handler is not executed for a replayed message.
8. Expired identifiers are removed from the cache.

### Day 32 Implementation Files

```text
day32_wk6/
├── __init__.py
├── replay_protection.py
├── test_replay_protection.py
├── test_replay_integration.py
└── README.md
```

The existing security and node modules are also updated:

```text
day5_wk1/
├── node.py
└── security.py
```

### Testing and Validation

The Day 32 unit tests validate:

- Acceptance of new message identifiers.
- Rejection of duplicate message identifiers.
- Acceptance of different message identifiers.
- Expiration of previously registered identifiers.
- Cleanup of expired entries.
- Rejection of invalid message identifiers.
- Maximum cache capacity enforcement.
- Concurrent access protection.

The TCP integration test verifies that:

- The first authenticated PING message is accepted.
- The same signed message is rejected when sent again.
- The request handler executes only once.

| Test Category | Result |
|---|---:|
| Replay protection unit tests | 13 passed |
| TCP replay integration tests | 1 passed |
| Total Day 32 tests | 14 passed |

### Day 32 Outcome

- Added unique UUID-based identifiers to signed messages.
- Strengthened authenticated message verification.
- Implemented an in-memory replay detection cache.
- Integrated replay rejection into incoming TCP request handling.
- Preserved existing task-level idempotency protection.
- Verified duplicate network message rejection through a real TCP integration test.

**Day 32 full project regression: 169/169 tests passed.**

*Security scope: The implemented replay cache protects incoming TCP requests handled by Node. The cache is in-memory and does not persist replay identifiers across node restarts. This implementation does not claim comprehensive replay protection for every UDP or other communication path.*

## 🛠️ Technology Stack

| Technology | Usage |
|---|---|
| Python | Core implementation |
| asyncio | Asynchronous operations |
| UDP / TCP | Network communication |
| JSON | Message encoding |
| cloudpickle | Function serialization |
| HMAC-SHA256 | Message authentication |
| SHA-1 | Node identifiers |
| UUID | Unique task, claim, request, and message identifiers |
| JSONL | Persistent logs, execution history, and idempotency journal |
| threading | Thread-safe replay cache access |
| pytest | Testing and validation |
| Git & GitHub | Version control |

## 📁 Project Structure

The project is organized into development-day folders, with shared core functionality maintained in the original modules.

```text
MeshWeaver/
│
├── day5_wk1/
│   ├── node.py
│   ├── security.py
│   ├── framing.py
│   ├── peer_table.py
│   ├── scheduler.py
│   ├── task_store.py
│   ├── worker.py
│   └── ...
│
├── day10_wk2/
├── day11_wk2/
├── day14_wk2/
│
├── day15_wk3/
├── day16_wk3/
├── day17_wk3/
├── day18_wk3/
├── day19_wk3/
│
├── day20_wk4/
├── day21_wk4/
├── day22_wk4/
├── day23_wk4/
├── day24_wk4/
├── day25_wk4/
│
├── day26_wk5/
├── day27_wk5/
├── day28_wk5/
├── day29_wk5/
├── day30_wk5/
├── day31_wk5/
│
├── day32_wk6/
│   ├── __init__.py
│   ├── replay_protection.py
│   ├── test_replay_protection.py
│   ├── test_replay_integration.py
│   └── README.md
│
├── data/
├── audit_logs/
├── requirements.txt
└── README.md
```

*The structure above highlights the principal development modules and shared project directories; individual folders may contain additional implementation and testing files.*

## 📅 Development Progress

MeshWeaver was developed incrementally across six development phases, with each milestone introducing and validating additional distributed-system capabilities.

| Development Phase | Focus | Status |
|---|---|---|
| Week 1 | Communication and core node foundations | Completed |
| Week 2 | Peer discovery, routing, and resource coordination | Completed |
| Week 3 | Routing reliability, analytics, and adaptive scheduling | Completed |
| Week 4 | Scheduler integration, distributed execution, recovery, and timeout management | Completed |
| Week 5 | Network testing, claim safety, node recovery, duplicate prevention, and worker failure simulation | Completed through Day 31 |
| Week 6 | Network message replay protection | Day 32 completed |

### Week 1 – Core Communication and Node Foundations

- **Day 1:** Implemented UDP PING/PONG communication and RTT measurement.
- **Day 2:** Added TCP message framing and large-message handling.
- **Day 3:** Implemented peer liveness monitoring with ALIVE, SUSPECT, and DEAD states.
- **Day 4:** Developed gossip, monitoring, scheduler, and task-store foundations.
- **Day 5:** Added persistent JSONL journaling, HMAC authentication, recovery auditing, and dashboards.
- **Day 6:** Implemented and tested task recovery.
- **Day 7:** Added remote function execution using cloudpickle.

### Week 2 – Peer Discovery and Distributed Routing

- Introduced 160-bit Kademlia node identifiers.
- Implemented XOR distance and K-bucket routing tables.
- Added bootstrap-based peer discovery.
- Implemented FIND_NODE and iterative lookup.
- Added resource monitoring and asynchronous resource gossip.
- Validated discovery and failure cleanup through a three-node cluster.
- Conducted a ten-node connectivity audit.

### Week 3 – Reliability and Intelligent Scheduling

- **Day 15:** Added routing reliability logging and local fallback.
- **Day 16:** Implemented execution tracking and persistent execution history.
- **Day 17:** Developed task analytics.
- **Day 18:** Introduced node reliability scoring and health classification.
- **Day 19:** Implemented reliability-aware scheduling using node resource and performance information.

### Week 4 – Task Coordination, Recovery, and Stress Testing

**Day 20 – Scheduler Integration and Remote Dispatch**

- Connected scheduling with live peer information.
- Integrated remote task execution and local fallback.

**Day 21 – Execution Tracking and Coordinator**

- Integrated persistent execution tracking with task dispatch.
- Developed a unified coordinator connecting scheduling, dispatching, and reliability updates.

**Day 22 – Bounded Task Recovery**

- Implemented recovery of unfinished tasks assigned to failed nodes.
- Added retry management and maximum retry enforcement.
- Added tests for reassignment and recovery exclusions.

**Day 23 – Load-Aware Reliability Scheduling**

- Extended reliability-aware scheduling with active-task workload information.
- Introduced configurable and capped workload penalties.
- Added tests for load-based node selection and scheduler behavior.

**Day 24 – Multi-Worker Stress Testing**

- Created a stress-testing module using the existing TaskStore.
- Submitted and processed 200 tasks using four concurrent workers.
- Validated task distribution and completion.
- Tested failed-worker task reassignment.
- Recorded execution time and task throughput.

**Day 25 – Distributed Task Timeout and Retry Management**

- Implemented timeout detection for long-running tasks.
- Added automatic requeueing of eligible timed-out tasks.
- Validated task reassignment to another worker.
- Enforced maximum retry limits.
- Ensured completed tasks are not requeued.
- Added validation for invalid timeout configurations.

### Week 5 – Network Testing, Recovery, and Persistent Duplicate Prevention

**Day 26 – Multi-Process Network Stress Testing**

- Developed an authenticated TCP network stress-testing module.
- Connected to ten independently running local node processes.
- Executed 1,000 HELLO/HELLO_ACK requests.
- Added concurrency limits and timeout handling.
- Measured response time, success rate, and request throughput.
- Achieved 1,000 successful requests with zero failures in the recorded run.

**Day 27 – Task Claim Safety**

- Introduced a unique `claim_id` field in the Task model.
- Added UUID-based claim identification.
- Integrated claim identification into the task-claiming workflow.
- Added dedicated claim safety implementation and tests.
- Verified claim ownership and claim identity during completion and failure operations.

**Day 28 – Node Failure Recovery**

- Created a dedicated node failure recovery component.
- Integrated recovery with the existing TaskStore.
- Added recovery of eligible unfinished tasks assigned to failed nodes.
- Added automated node recovery tests.

**Day 29 – Duplicate Execution Prevention**

- Created the `DuplicateExecutionGuard` component.
- Added idempotency-key-based duplicate request detection.
- Implemented asynchronous locking for concurrent duplicate submissions.
- Cached successful task acceptance responses.
- Integrated the guard into the node request-handling workflow.
- Added UUID-based request identification in RemoteExecutor.
- Propagated request IDs when forwarding tasks.
- Added six automated tests for duplicate submission behavior.

**Day 30 – Persistent Idempotency Cache**

- Extended `DuplicateExecutionGuard` to support a persistent journal path.
- Implemented JSONL-based storage of accepted responses.
- Added automatic cache restoration during initialization.
- Integrated a node-specific duplicate request journal.
- Added handling for corrupted journal entries.
- Ensured rejected responses are not persisted.
- Added three automated tests for persistent cache behavior.

**Day 31 – Worker Failure Simulation and Recovery**

- Added a worker failure simulator that reuses the existing node recovery component.
- Simulated worker crashes and recovery of unfinished tasks.
- Added execution-timeout simulation using the existing TaskStore timeout recovery.
- Cleared stale claim identifiers when tasks are recovered.
- Validated reassignment to another worker and rejection of stale completion attempts.
- Added retry-limit, repeated-crash, invalid-worker, and failure-report tests.
- Added eight dedicated Day 31 tests; all eight passed.

### Week 6 – Network Security and Replay Protection

**Day 32 – Network Message Replay Protection**

- Added UUID-based message identifiers to signed network messages.
- Extended HMAC verification to validate message identifiers.
- Implemented an in-memory replay detection cache.
- Added duplicate message rejection and expiration handling.
- Integrated replay protection into incoming TCP request processing.
- Preserved the existing Day 29 duplicate execution guard.
- Added 13 unit tests and one TCP integration test.
- Achieved 169 passing tests in the complete project regression suite.

## 🧪 Testing and Validation

MeshWeaver uses `pytest` for automated testing and validation of its components.

### Run the Complete Test Suite

```powershell
python -m pytest -v
```

### Run Individual Development Test Suites

```powershell
python -m pytest day19_wk3/ -v
python -m pytest day20_wk4/ -v
python -m pytest day21_wk4/ -v
python -m pytest day22_wk4/ -v
python -m pytest day23_wk4/ -v
python -m pytest day24_wk4/ -v
python -m pytest day25_wk4/ -v
python -m pytest day26_wk5/ -v
python -m pytest day27_wk5/ -v
python -m pytest day28_wk5/ -v
python -m pytest day29_wk5/ -v
python -m pytest day30_wk5/ -v
python -m pytest day31_wk5/ -v
python -m pytest day32_wk6/ -v
```

### Day 29 and Day 30 Combined Testing

```powershell
python -m pytest day29_wk5/ day30_wk5/ -v
```

**Combined result: 9/9 tests passed.**

### Day 32 Testing

```powershell
python -m pytest day32_wk6/test_replay_protection.py -v
python -m pytest day32_wk6/test_replay_integration.py -v
```

**Day 32 result: 14/14 tests passed.**

### Verified Milestone Results

| Milestone | Verified Result |
|---|---|
| Day 14 Three-Node Integration | Three-node integration test passed |
| Day 22 Recovery | 5 tests passed |
| Day 23 Load-Aware Scheduling | 9 tests passed |
| Day 24 Stress Testing | 4 tests passed |
| Day 24 Task Processing | 200/200 tasks completed |
| Day 25 Timeout Management | 6 tests passed |
| Day 26 Network Stress Testing | 9 tests passed |
| Day 26 Network Requests | 1,000/1,000 successful |
| Day 27 Claim Safety | 5 dedicated tests |
| Day 28 Node Recovery | 5 dedicated tests |
| Day 29 Duplicate Prevention | 6 tests passed |
| Day 30 Persistent Idempotency | 3 tests passed |
| Day 29 + Day 30 Combined | 9 tests passed |
| Day 31 Worker Failure Simulation | 8 tests passed |
| Day 32 Replay Protection | 14 tests passed |
| Full Project Regression after Day 31 | 155 tests passed |
| Full Project Regression after Day 32 | **169 tests passed** |

**Latest full project regression: 169/169 tests passed (20.69 seconds).**

*Individual milestone results are reported separately from the complete project regression suite.*

## 🚀 Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/Moulya-k-m/MeshWeaver.git
cd MeshWeaver
```

### 2. Switch to the Development Branch

```bash
git checkout Navya
```

### 3. Create a Virtual Environment

```bash
py -m venv .venv
```

### 4. Activate the Environment

**Windows PowerShell:**

```powershell
.\.venv\Scripts\Activate.ps1
```

### 5. Configure the Environment

Set the required message authentication secret:

```powershell
$env:MESHWEAVER_SECRET = "your-secret-key"
```

Use the same secret across nodes that need to authenticate one another.

### 6. Install Dependencies

```bash
pip install -r requirements.txt
```

### 7. Run the Tests

```bash
python -m pytest -v
```

## 🔄 Project Roadmap

- [x] UDP/TCP communication and message framing
- [x] Peer discovery and routing
- [x] Resource monitoring and gossip
- [x] Authenticated resource reports
- [x] Three-node integration testing
- [x] Routing reliability and local fallback
- [x] Execution tracking and persistent history
- [x] Task analytics and node reliability
- [x] Reliability-aware scheduling
- [x] Remote task execution and scheduler integration
- [x] Unified coordinator integration
- [x] Bounded failed-node task recovery
- [x] Retry limit enforcement
- [x] Load-aware scheduling implementation
- [x] In-process concurrent-worker task distribution validation
- [x] In-process task recovery validation
- [x] 200-task stress test
- [x] Task timeout detection
- [x] Automatic task requeueing
- [x] Timeout retry-limit enforcement
- [x] Authenticated TCP network stress testing
- [x] Ten-process local network test
- [x] Unique task claim identification
- [x] Task claim safety implementation
- [x] Dedicated node failure recovery component
- [x] Idempotency-based duplicate submission protection
- [x] Concurrent duplicate submission tests
- [x] Persistent duplicate request cache across node restarts
- [x] JSONL journal recovery and corrupted-entry handling
- [x] Worker crash simulation and unfinished task recovery
- [x] Execution timeout failure simulation
- [x] Stale claim invalidation during task recovery
- [x] Failure history and task-state reporting
- [x] Unique authenticated network message identifiers
- [x] TCP network message replay protection
- [x] Replay cache expiration and capacity management
- [x] Replay protection unit and integration testing
- [ ] Real multi-machine network stress testing
- [ ] Larger-scale cluster benchmarking
- [ ] Expanded end-to-end network failure testing
- [ ] Persistent replay detection across node restarts
- [ ] Expanded replay protection for other communication paths

## 👩‍💻 Project Information

| Detail | Information |
|---|---|
| Project | MeshWeaver |
| Organization | Infotact Solutions |
| Domain | Distributed Systems & Edge Computing |
| Language | Python |
| Architecture | Decentralized Peer-to-Peer |
| Development Branch | Navya |
| Latest Milestone | Day 32 |
| Day 31 Tests | 8 passed |
| Day 32 Tests | 14 passed |
| Full Project Regression | 169 passed |
| Repository | [Moulya-k-m/MeshWeaver](https://github.com/Moulya-k-m/MeshWeaver) |

---

<div align="center">

### 🕸️ MeshWeaver

**Decentralized Communication · Reliable Routing · Intelligent Scheduling · Fault Tolerance · Persistent Idempotency · Replay Protection**

*Building a more resilient approach to distributed task processing.*

Developed as part of the Infotact Solutions internship project.

**Week 6 · Day 32 Reached**

</div>