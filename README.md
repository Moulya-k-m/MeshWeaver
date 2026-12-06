# 🕸️ MeshWeaver

### Zero-Dependency P2P Async Task Broker

**A Decentralized Task Processing System Built with Python**

---

## 📌 Overview

**MeshWeaver** is a decentralized peer-to-peer asynchronous task broker developed using Python. It enables multiple independent nodes to discover one another, exchange resource information, distribute tasks, and execute workloads without relying on centralized message brokers such as Redis or RabbitMQ.

The project focuses on building a fault-aware distributed system that combines peer discovery, Kademlia-style routing, resource monitoring, intelligent scheduling, remote execution, execution tracking, and failure recovery.

By considering node reliability, available resources, execution performance, and current workload information, MeshWeaver aims to make intelligent task distribution decisions across participating nodes.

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
    G --> U[Task Claim Identification]
    U --> V[Claim Safety]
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
11. **Claim Safety:** Unique claim identifiers are introduced to distinguish individual task claims.
12. **Stress Testing:** Concurrent workers and real TCP connections validate task processing and network communication.

## ✨ Key Features

| Feature | Description |
|---|---|
| Peer-to-Peer Communication | Decentralized communication using UDP and TCP |
| Peer Discovery | Bootstrap-based discovery of available nodes |
| Kademlia-Style Routing | Node identification, routing tables, and FIND_NODE lookup |
| Resource Monitoring | CPU, RAM, and active-task monitoring |
| Resource Gossip | Asynchronous exchange of resource information |
| Secure Resource Reports | HMAC-SHA256-based message authentication |
| Failure Detection | Identification and cleanup of unavailable peers |
| Reliability-Aware Scheduling | Node selection using historical reliability and resource information |
| Load-Aware Scheduling | Workload-based adjustment of scheduling scores |
| Remote Task Execution | Dispatch and execution of tasks on remote nodes |
| Local Fallback | Local execution when no eligible remote node is available |
| Execution Tracking | Persistent records of task execution events |
| Task Analytics | Analysis of execution history and performance |
| Node Reliability | Classification of nodes based on historical success rates |
| Bounded Task Recovery | Requeueing unfinished tasks with retry limit enforcement |
| Multi-Worker Stress Testing | Concurrent task processing and worker distribution validation |
| Task Timeout Detection | Identification of tasks exceeding configured execution time |
| Automatic Task Requeueing | Requeueing eligible timed-out tasks |
| Retry Management | Enforcement of maximum retry limits |
| Network Stress Testing | Authenticated TCP request/response testing across multiple node processes |
| Task Claim Identification | Unique UUID-based identifiers for task claims |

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

### Day 24 Test Coverage

- High-volume task completion.
- Task distribution across multiple workers.
- Failed-node task reassignment.
- Prevention of recovery for completed tasks.

**Day 24 test result: 4/4 tests passed.**

*Note: This is an in-process concurrent-worker stress test using TaskStore. It is not a multi-machine network benchmark.*

## ⏱️ Day 25 – Distributed Task Timeout and Retry Management

Day 25 introduces timeout handling for distributed task execution, preventing tasks from remaining in the RUNNING state indefinitely.

### Key Implementations

- **Timeout Detection:** Identifies tasks that exceed their allowed execution time.
- **Automatic Requeueing:** Moves eligible timed-out tasks back to the pending queue.
- **Worker Reassignment:** Allows another available worker to claim a requeued task.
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

### Day 25 Test Coverage

| Test Case | Result |
|---|---|
| Timed-out task is requeued | PASS |
| Non-timed-out task is not requeued | PASS |
| Another worker can claim a timed-out task | PASS |
| Maximum retry limit is respected | PASS |
| Completed task is not requeued | PASS |
| Invalid timeout is rejected | PASS |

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

<details>
<summary>Day 26 test coverage</summary>

- Successful authenticated network connections.
- Multiple request volumes.
- Unavailable-node failure handling.
- Invalid configuration validation.
- Repeated-run metric reset.

**Day 26 test result: 9/9 tests passed.**

</details>

*Note: These results represent authenticated TCP HELLO/HELLO_ACK request-response throughput across ten local node processes. They do not represent remote multi-machine task-execution throughput or a cross-network benchmark.*

### Run the Network Stress Test

Start ten MeshWeaver node processes on ports 8001–8010, then execute:

```powershell
python day26_wk5/run_network_stress.py
```

## 🔐 Day 27 – Task Claim Safety

Day 27 introduces task claim identification and claim-related safety improvements to the asynchronous task-processing system.

In a distributed task broker, workers claim pending tasks before executing them. Tracking individual claims provides a way to distinguish separate claim attempts and improves task ownership management.

### Key Implementations

- **Unique Claim Identification:** Introduces a `claim_id` field in the Task model.
- **UUID Generation:** Generates a unique identifier when a worker claims a task.
- **TaskStore Integration:** Integrates claim identification into the existing asynchronous task-claiming workflow.
- **Task Lifecycle Support:** Extends the existing task model with claim-related information.
- **Automated Validation:** Includes dedicated tests for claim safety.

### Claim Identification

Each task contains a claim identifier.

When a worker claims a pending task, a UUID is generated:

```python
task.claim_id = str(uuid.uuid4())
```

This provides a unique identity for the generated claim.

### Day 27 Implementation Files

```text
day27_wk5/
│
├── __init__.py
├── claim_safety.py
├── test_claim_safety.py
└── README.md
```

### Testing

Run the Day 27 test suite:

```bash
python -m pytest day27_wk5 -v
```

The combined Day 5 and Day 27 regression verification completed successfully:

**13 tests passed.**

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
| UUID | Unique task claim identifiers |
| JSONL | Persistent logs and execution history |
| pytest | Testing and validation |
| Git & GitHub | Version control |

## 📅 Development Progress

MeshWeaver was developed incrementally across five development weeks, with each milestone introducing and validating additional distributed-system capabilities.

| Development Phase | Focus | Status |
|---|---|---|
| Week 1 | Communication and core node foundations | Completed |
| Week 2 | Peer discovery, routing, and resource coordination | Completed |
| Week 3 | Routing reliability, analytics, and adaptive scheduling | Completed |
| Week 4 | Scheduler integration, distributed execution, recovery, and timeout management | Completed through Day 25 |
| Week 5 | Network stress testing and task claim safety | Day 27 reached |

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

### Week 5 – Network Testing and Task Claim Safety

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
- Verified Day 5 and Day 27 changes through combined regression testing.

## 🧪 Testing and Validation

MeshWeaver uses `pytest` for automated testing and validation of its components.

### Run the Complete Test Suite

```bash
python -m pytest -v
```

### Run Individual Development Test Suites

```bash
python -m pytest day19_wk3 -v
python -m pytest day20_wk4 -v
python -m pytest day21_wk4 -v
python -m pytest day22_wk4 -v
python -m pytest day23_wk4 -v
python -m pytest day24_wk4 -v
python -m pytest day25_wk4 -v
python -m pytest day26_wk5 -v
python -m pytest day27_wk5 -v
```

### Verified Milestone Results

| Milestone | Verified Result |
|---|---|
| Day 14 Three-Node Integration | 1 integration test passed after clearing occupied UDP ports |
| Day 22 Recovery | 5 tests passed |
| Day 23 Load-Aware Scheduling | 9 tests passed |
| Day 24 Stress Testing | 4 tests passed |
| Day 24 Task Processing | 200/200 tasks completed |
| Day 25 Timeout Management | 6 tests passed |
| Day 26 Network Stress Testing | 9 tests passed |
| Day 26 Network Requests | 1,000/1,000 successful |
| Day 5 + Day 27 Regression | 13 tests passed |

*The 13-test result is for the combined Day 5 and Day 27 test run, not a standalone Day 27 test count.*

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
- [x] Day 27 claim safety implementation and tests
- [ ] Real multi-machine network stress testing
- [ ] Larger-scale cluster benchmarking
- [ ] Expanded end-to-end network failure testing

## 👩‍💻 Project Information

| Detail | Information |
|---|---|
| Project | MeshWeaver |
| Organization | Infotact Solutions |
| Domain | Distributed Systems & Edge Computing |
| Language | Python |
| Architecture | Decentralized Peer-to-Peer |
| Development Branch | Navya |
| Latest Milestone | Day 27 |
| Latest Combined Verification | 13 tests passed |
| Repository | [Moulya-k-m/MeshWeaver](https://github.com/Moulya-k-m/MeshWeaver) |

---

<div align="center">

### 🕸️ MeshWeaver

**Decentralized Communication · Reliable Routing · Intelligent Scheduling · Fault Tolerance · Network Stress Testing**

*Building a more resilient approach to distributed task processing.*

Developed as part of the Infotact Solutions internship project.

**Week 5 · Day 27 Reached**

</div>