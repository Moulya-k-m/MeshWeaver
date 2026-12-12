# 🕸️ MeshWeaver
### Zero-Dependency P2P Async Task Broker

**A Decentralized Task Processing System Built with Python**

---

## 📌 Overview

**MeshWeaver** is a decentralized peer-to-peer asynchronous task broker developed using Python. It enables multiple independent nodes to discover one another, exchange resource information, distribute tasks, and execute workloads without relying on centralized message brokers such as Redis or RabbitMQ.

The project focuses on building a fault-aware distributed system combining peer discovery, Kademlia-style routing, resource monitoring, intelligent scheduling, remote execution, execution tracking, authentication, and failure recovery.

MeshWeaver incorporates persistent task tracking, duplicate submission protection, worker failure simulation, and persistent network message replay protection to improve reliability and security.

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
- Prevent duplicate task submissions using idempotency keys.
- Implement persistent duplicate request caching.
- Simulate worker crashes and execution timeouts.
- Implement HMAC-based message authentication.
- Prevent replayed network messages.
- Validate the system through automated and network stress testing.

## 🏗️ System Architecture

MeshWeaver follows a peer-to-peer architecture in which nodes communicate and coordinate directly.

```mermaid
flowchart TD
    A[Peer Nodes] --> B[Peer Discovery]
    B --> C[Kademlia Routing]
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

    R[Task Timeout] --> S[Retry Management]
    S --> G

    T[Task Submission] --> U[Duplicate Execution Guard]
    U --> G
    U --> V[Persistent Idempotency Journal]

    W[Network Message] --> X[HMAC Authentication]
    X --> Y[Replay Protection]
    Y --> G
    Y --> Z[Persistent Replay Journal]
```

### How It Works

1. **Peer Discovery:** Nodes discover and establish communication with other peers.
2. **Routing:** Peer information is maintained using Kademlia-style routing.
3. **Resource Monitoring:** Each node monitors CPU, RAM, and active workload.
4. **Resource Gossip:** Nodes exchange resource reports asynchronously.
5. **Intelligent Scheduling:** The scheduler evaluates reliability, resources, execution performance, and current workload.
6. **Task Dispatch:** Tasks are assigned to eligible remote nodes or handled through local execution.
7. **Execution Tracking:** Task submissions, assignments, completions, and failures are recorded.
8. **Failure Recovery:** Unfinished tasks from failed nodes can be requeued within configured retry limits.
9. **Timeout Management:** Tasks exceeding their execution timeout can be requeued.
10. **Duplicate Protection:** Repeated requests using the same idempotency key reuse cached acceptance responses.
11. **Authentication:** Network messages are authenticated using HMAC-SHA256.
12. **Replay Protection:** Previously received message identifiers are rejected before request execution.
13. **Persistent Replay Detection:** Replay identifiers are stored in JSONL journals and restored when nodes restart.

## ✨ Key Features

| Feature | Description |
|---|---|
| P2P Communication | Decentralized UDP and TCP communication |
| Peer Discovery | Bootstrap-based peer discovery |
| Kademlia Routing | Node IDs, XOR distance, K-buckets and FIND_NODE |
| Resource Monitoring | CPU, RAM and active-task monitoring |
| Resource Gossip | Asynchronous resource exchange |
| HMAC Authentication | SHA-256-based message authentication |
| Replay Protection | Duplicate authenticated message rejection |
| Persistent Replay Detection | JSONL-based replay history restoration |
| Reliability Scheduling | Historical node reliability scoring |
| Load-Aware Scheduling | Workload-based scheduling adjustment |
| Remote Execution | Distributed task execution |
| Local Fallback | Local execution when remote forwarding fails |
| Execution Tracking | Persistent execution history |
| Task Analytics | Execution and performance analysis |
| Node Recovery | Recovery of unfinished tasks |
| Timeout Management | Timeout detection and retry handling |
| Claim Safety | UUID-based task claim validation |
| Duplicate Protection | Idempotency-based duplicate submission prevention |
| Persistent Idempotency | JSONL-based cache restoration |
| Worker Failure Simulation | Simulated crashes and recovery |

## 🧠 Intelligent Scheduling

MeshWeaver uses reliability-aware scheduling to select suitable nodes for task execution.

The scheduler considers:

- **Node Reliability:** Historical task success rate.
- **CPU Availability:** Available processing capacity.
- **RAM Availability:** Available memory.
- **Execution Performance:** Historical execution time.
- **Current Workload:** Number of active tasks.

### Reliability-Aware Scheduling – Day 19

Introduced weighted scoring based on node reliability, CPU availability, RAM availability, and execution performance.

### Load-Aware Scheduling – Day 23

Introduced a workload penalty to prevent repeatedly selecting heavily loaded nodes.

```text
Load Penalty = min(Active Tasks × 2, 30)

Final Score = Base Score - Load Penalty
```

## 🛡️ Fault Tolerance and Recovery

MeshWeaver includes mechanisms to handle node failures and reduce the impact of interrupted task execution.

- Detects unavailable peers.
- Removes dead peers from eligible scheduling candidates.
- Supports local fallback.
- Identifies unfinished tasks assigned to failed nodes.
- Requeues eligible tasks.
- Enforces configurable retry limits.
- Detects execution timeouts.
- Supports task reassignment.
- Invalidates stale task claims.
- Records failure events and task-state summaries.
- Simulates worker crashes and validates recovery behavior.

## ⚡ Day 24 – Multi-Worker Stress Testing

Validated high-volume task processing using four concurrent in-process workers.

| Parameter | Value |
|---|---:|
| Tasks submitted | 200 |
| Workers | 4 |
| Tasks per worker | 50 |
| Tasks completed | 200 |

### Verified Results

| Metric | Result |
|---|---:|
| Task completion | 200/200 |
| Execution time | 0.1125 seconds |
| Throughput | 1,777.32 tasks/second |
| Tests passed | 4/4 |

*This is an in-process concurrent-worker stress test, not a multi-machine network benchmark.*

## ⏱️ Day 25 – Task Timeout and Retry Management

- Implemented timeout detection.
- Added automatic requeueing.
- Supported worker reassignment.
- Enforced retry limits.
- Prevented completed tasks from being unnecessarily requeued.
- Added timeout configuration validation.

**Day 25 test result: 6/6 passed.**

## 🌐 Day 26 – Multi-Process Network Stress Testing

Developed an authenticated TCP network stress-testing module.

### Configuration

| Parameter | Value |
|---|---:|
| Node processes | 10 |
| TCP ports | 8001–8010 |
| Requests per node | 100 |
| Total requests | 1,000 |
| Maximum concurrency | 50 |

### Verified Results

| Metric | Result |
|---|---:|
| Successful requests | 1,000 |
| Failed requests | 0 |
| Success rate | 100% |
| Average response time | 26.16 ms |
| Total duration | 0.633 seconds |
| Throughput | 1,580.67 requests/second |
| Tests passed | 9/9 |

*These results represent authenticated TCP HELLO/HELLO_ACK communication across ten local node processes. They do not represent remote multi-machine task-execution throughput.*

## 🔐 Day 27 – Task Claim Safety

- Introduced UUID-based task claim identification.
- Integrated `claim_id` into the Task model.
- Validated task ownership and claim identity.
- Prevented stale workers from completing tasks.
- Added dedicated claim safety tests.

**Day 27: Five dedicated claim safety tests.**

## ♻️ Day 28 – Node Failure Recovery

- Created a dedicated node failure recovery component.
- Integrated recovery with TaskStore.
- Identified unfinished tasks assigned to failed nodes.
- Requeued eligible tasks.
- Enforced retry restrictions.

**Day 28: Five dedicated recovery tests.**

## 🔁 Day 29 – Duplicate Execution Prevention

Introduced the `DuplicateExecutionGuard` component.

- Idempotency-key-based duplicate request detection.
- Successful response caching.
- Asynchronous locking for concurrent duplicate requests.
- RemoteExecutor integration.
- Request ID propagation during task forwarding.
- Protection against repeated task acceptance.

**Day 29: 6/6 tests passed.**

## 💾 Day 30 – Persistent Idempotency Cache

Extended duplicate execution protection using JSONL-based persistence.

- Stores successful task acceptance responses.
- Restores cached responses during initialization.
- Handles corrupted journal entries.
- Prevents rejected responses from being persisted.
- Integrates node-specific duplicate request journals.
- Preserves concurrency protection.

**Day 30: 3/3 tests passed.**

## 🚨 Day 31 – Worker Failure Simulation and Recovery

Introduced a dedicated worker failure simulator.

- Simulates worker crashes.
- Recovers unfinished tasks.
- Simulates execution timeouts.
- Supports worker reassignment.
- Invalidates stale claim identifiers.
- Enforces retry limits.
- Records failure history.
- Generates task-state reports.

The simulator reuses existing recovery and timeout components instead of duplicating their logic.

**Day 31: 8/8 tests passed.**

## 🔐 Day 32 – Network Message Replay Protection

Introduced network message replay protection to strengthen authenticated communication.

### Key Implementations

**1. Unique Message Identification**

- Added UUID-based `message_id` to signed messages.
- Generates a fresh identifier for every signed transmission.
- Includes message identifiers in HMAC calculations.

**2. Message Authentication**

- HMAC-SHA256 verification.
- Constant-time signature comparison.
- Message timestamp validation.
- Ten-second message freshness window.
- Invalid message identifier rejection.

**3. Replay Protection**

Introduced a dedicated `ReplayProtection` component.

- Tracks previously received message identifiers.
- Rejects duplicate messages.
- Supports configurable expiration.
- Implements cache cleanup.
- Limits cache capacity to 10,000 entries.
- Uses thread-safe cache access.

**4. Node Integration**

- Integrated replay protection into the Node class.
- Checks authenticated incoming TCP messages.
- Rejects replayed messages before request execution.
- Preserves existing duplicate execution protection.

**Day 32 initial test result: 14/14 passed.**

## 💾 Day 33 – Persistent Network Replay Protection

Day 33 extends Day 32 replay protection to retain previously received message identifiers across node restarts.

Previously, replay identifiers were maintained only in memory. Restarting a node would clear its replay detection history.

### Key Implementations

- Introduced persistent replay journaling using JSONL.
- Added configurable replay journal paths.
- Restores previously registered message identifiers during initialization.
- Persists newly accepted message identifiers.
- Rejects previously received messages after node restarts.
- Retains TTL-based expiration.
- Preserves maximum cache capacity.
- Integrates node-specific replay journals into the Node class.

### Replay Persistence Workflow

1. A node receives an authenticated network message.
2. HMAC verification validates its authenticity.
3. ReplayProtection checks the message identifier.
4. New identifiers are recorded in memory and the JSONL journal.
5. Duplicate identifiers are rejected.
6. When the node restarts, previously recorded identifiers are restored.
7. Replayed messages within the validity window remain rejected.
8. Expired identifiers become eligible for acceptance again.

### Journal Storage

```text
data/
└── node_<tcp_port>_replay.jsonl
```

### Day 33 Testing

Dedicated tests cover:

- Replay detection after simulated node restart.
- Acceptance of expired messages after restart.

The existing Day 32 test suite also validates replay detection, expiration, capacity management, and concurrent access.

**Latest verified full-project regression before adding the standalone Day 33 tests: 170 tests passed.**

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
| UUID | Unique task, request, claim and message identifiers |
| JSONL | Persistent journals and execution history |
| threading | Thread-safe replay cache |
| pytest | Automated testing |
| Git & GitHub | Version control |

## 📁 Project Structure

```text
MeshWeaver/
│
├── day1_wk1/
├── day2_wk1/
├── day3_wk1/
├── day4_wk1/
├── day5_wk1/
│   ├── node.py
│   ├── security.py
│   ├── framing.py
│   ├── scheduler.py
│   ├── task_store.py
│   └── ...
│
├── day6_wk1/
├── day7_wk1/
├── day8_wk2/
├── day9_wk2/
├── day10_wk2/
├── day11_wk2/
├── day12_day13_wk2/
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
│   ├── replay_protection.py
│   ├── test_replay_protection.py
│   ├── test_replay_integration.py
│   └── README.md
│
├── day33_wk6/
│   ├── __init__.py
│   ├── test_persistent_replay.py
│   └── README.md
│
├── data/
├── audit_logs/
├── requirements.txt
└── README.md
```

*Shared security implementation remains in the core Day 5 node and security modules, while development-day folders contain their corresponding features and tests.*

## 📅 Development Progress

| Development Phase | Focus | Status |
|---|---|---|
| Week 1 | Communication and core node foundations | Completed |
| Week 2 | Peer discovery, routing and resource coordination | Completed |
| Week 3 | Routing reliability, analytics and scheduling | Completed |
| Week 4 | Distributed execution, recovery and timeout management | Completed |
| Week 5 | Network testing, task safety and failure recovery | Completed through Day 31 |
| Week 6 | Authentication and replay protection | Day 33 implementation in progress |

## 🧪 Testing and Validation

MeshWeaver uses pytest for automated testing.

### Run the Complete Test Suite

```powershell
python -m pytest -v
```

### Run Individual Test Suites

```powershell
python -m pytest day24_wk4/ -v
python -m pytest day25_wk4/ -v
python -m pytest day26_wk5/ -v
python -m pytest day27_wk5/ -v
python -m pytest day28_wk5/ -v
python -m pytest day29_wk5/ -v
python -m pytest day30_wk5/ -v
python -m pytest day31_wk5/ -v
python -m pytest day32_wk6/ -v
python -m pytest day33_wk6/ -v
```

### Verified Milestone Results

| Milestone | Verified Result |
|---|---|
| Day 14 | Three-node integration |
| Day 22 | 5 tests passed |
| Day 23 | 9 tests passed |
| Day 24 | 4 tests passed |
| Day 24 | 200/200 tasks completed |
| Day 25 | 6 tests passed |
| Day 26 | 9 tests passed |
| Day 26 | 1,000/1,000 network requests successful |
| Day 27 | 5 dedicated claim safety tests |
| Day 28 | 5 dedicated recovery tests |
| Day 29 | 6 tests passed |
| Day 30 | 3 tests passed |
| Day 31 | 8 tests passed |
| Day 32 | 14 initial tests passed; 15 after persistence enhancement |
| Full regression | 169 initially; 170 after persistence enhancement |

*The Day 33 standalone tests have been added, but their final execution and the updated full regression count must be verified before marking the milestone fully validated.*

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

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 5. Configure Environment Variables

```powershell
$env:MESHWEAVER_SECRET = "your-secret-key"
```

Use the same secret across nodes that need to authenticate one another.

### 6. Install Dependencies

```bash
pip install -r requirements.txt
```

### 7. Run Tests

```powershell
python -m pytest -v
```

## 🔄 Project Roadmap

### Completed

- [x] UDP/TCP communication and message framing
- [x] Peer discovery and Kademlia-style routing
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
- [x] Load-aware scheduling
- [x] 200-task stress testing
- [x] Task timeout detection and automatic requeueing
- [x] Authenticated TCP network stress testing
- [x] Ten-process local network testing
- [x] Task claim safety
- [x] Dedicated node failure recovery
- [x] Idempotency-based duplicate submission protection
- [x] Persistent duplicate request cache
- [x] Worker crash simulation and unfinished task recovery
- [x] Execution timeout failure simulation
- [x] Stale claim invalidation
- [x] Failure history and task-state reporting
- [x] Unique authenticated network message identifiers
- [x] TCP network message replay protection
- [x] Replay cache expiration and capacity management
- [x] Persistent replay detection implementation across node restarts

### Remaining Work

- [ ] Expanded replay protection for other communication paths
- [ ] Real multi-machine network stress testing
- [ ] Larger-scale cluster benchmarking
- [ ] Expanded end-to-end network failure testing
- [ ] Final integration and regression testing
- [ ] Final project documentation and demonstration

## 👩‍💻 Project Information

| Detail | Information |
|---|---|
| Project | MeshWeaver |
| Organization | Infotact Solutions |
| Domain | Distributed Systems & Edge Computing |
| Language | Python |
| Architecture | Decentralized Peer-to-Peer |
| Development Branch | Navya |
| Latest Milestone | Day 33 – Implementation in progress |
| Day 32 Tests | 15 passed after persistence enhancement |
| Full Project Regression | 170 passed (latest verified) |
| Repository | [Moulya-k-m/MeshWeaver](https://github.com/Moulya-k-m/MeshWeaver) |

---

<div align="center">

### 🕸️ MeshWeaver

**Decentralized Communication · Reliable Routing · Intelligent Scheduling · Fault Tolerance · Persistent Idempotency · Replay Protection**

*Building a more resilient approach to distributed task processing.*

Developed as part of the Infotact Solutions internship project.

**Week 6 · Day 33**

</div>