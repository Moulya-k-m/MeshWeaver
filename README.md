# 🕸️ MeshWeaver
### Zero-Dependency P2P Async Task Broker

**A Decentralized Task Processing System Built with Python**

![Python](https://img.shields.io/badge/Python-3.x-blue?logo=python)
![Architecture](https://img.shields.io/badge/Architecture-Peer--to--Peer-purple)
![Domain](https://img.shields.io/badge/Domain-Distributed%20Systems-orange)
![Status](https://img.shields.io/badge/Status-Week%204%20Completed-success)

---

## 📌 Overview

**MeshWeaver** is a decentralized peer-to-peer asynchronous task broker developed using Python. It enables multiple independent nodes to discover one another, exchange resource information, distribute tasks, and execute workloads without relying on centralized message brokers such as Redis or RabbitMQ.

The project focuses on building a fault-aware distributed system that combines peer discovery, resource monitoring, intelligent scheduling, remote execution, execution tracking, and failure recovery.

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
- Improve fault tolerance and distributed task coordination.
- Validate task processing through stress testing and automated tests.

## 🏗️ System Architecture

MeshWeaver follows a peer-to-peer architecture in which nodes communicate and coordinate directly.

```mermaid
flowchart TD
    A[Peer Nodes] --> B[Peer Discovery]
    B --> C[Routing and Peer Management]
    C --> D[Resource Monitoring]
    D --> E[Resource Gossip]
    E --> F[Intelligent Scheduler]
    F --> G[Scheduler Integration]
    G --> H[Task Dispatcher]
    H --> I[Remote Execution]
    H --> J[Local Fallback]
    I --> K[Task Processing]
    J --> K
    K --> L[Execution Tracking]
    L --> M[Persistent History]
    M --> N[Task Analytics]
    M --> O[Node Reliability]
    O --> F
    P[Failure Detection] --> Q[Task Recovery]
    Q --> R[Task Reassignment]
    R --> H
```

### How It Works

1. **Peer Discovery:** Nodes discover and establish communication with other peers.
2. **Routing:** Peer information is maintained using Kademlia-style routing.
3. **Resource Monitoring:** Each node monitors its CPU, RAM, and active workload.
4. **Resource Gossip:** Nodes exchange resource reports asynchronously.
5. **Intelligent Scheduling:** The scheduler evaluates node reliability, resource availability, execution performance, and current workload.
6. **Task Dispatch:** Tasks are assigned to eligible remote nodes or handled through local execution when appropriate.
7. **Execution Tracking:** Task submissions, assignments, completions, and failures are recorded.
8. **Reliability Analysis:** Historical execution data helps evaluate node reliability.
9. **Failure Recovery:** Unfinished tasks from failed nodes can be requeued and reassigned within configured retry limits.
10. **Stress Testing:** Concurrent workers process submitted tasks to validate distribution, completion, and recovery behavior.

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

## 🧠 Intelligent Scheduling

MeshWeaver uses reliability-aware scheduling to select suitable nodes for task execution.

The scheduler considers:

- **Node Reliability:** Historical task success rate.
- **CPU Availability:** Available processing capacity.
- **RAM Availability:** Available memory.
- **Execution Performance:** Historical execution time.
- **Current Workload:** Number of active tasks reported by a node.

### Load-Aware Scheduling – Day 23

The load-aware scheduling enhancement extends the existing reliability-aware scheduler by introducing a workload penalty.

```text
Load Penalty = min(Active Tasks × 2, 30)

Final Score = Base Score - Load Penalty
```

This helps prevent repeatedly selecting a highly ranked node when it is already handling several active tasks.

The workload penalty is configurable and capped so that workload information influences scheduling without completely replacing reliability and resource-based decisions.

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

**Test result: 4/4 Day 24 tests passed.**

*Note: This is an in-process concurrent-worker stress test using TaskStore. It does not represent a four-machine network benchmark or real distributed network stress test.*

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
| JSONL | Persistent logs and execution history |
| pytest | Testing and validation |
| Git & GitHub | Version control |

## 📅 Development Progress

MeshWeaver was developed incrementally across four development weeks, with each milestone introducing and validating additional distributed-system capabilities.

| Development Phase | Focus | Status |
|---|---|---|
| Week 1 | Communication and core node foundations | Completed |
| Week 2 | Peer discovery, routing, and resource coordination | Completed |
| Week 3 | Routing reliability, analytics, and adaptive scheduling | Completed |
| Week 4 | Scheduler integration, distributed execution, recovery, and stress testing | Completed |

### Development Milestones

**Week 1 – Core Communication and Node Foundations**

- Implemented UDP PING/PONG communication and RTT measurement.
- Added TCP message framing and large-message handling.
- Implemented peer liveness monitoring.
- Developed gossip, monitoring, scheduler, and task-store foundations.
- Added persistent JSONL journaling and HMAC authentication.
- Implemented recovery auditing and remote function execution.

**Week 2 – Peer Discovery and Distributed Routing**

- Introduced 160-bit Kademlia node identifiers.
- Implemented XOR distance and K-bucket routing tables.
- Added bootstrap-based peer discovery.
- Implemented FIND_NODE and iterative lookup.
- Added resource monitoring and asynchronous resource gossip.
- Validated discovery and failure cleanup through a three-node cluster.

**Week 3 – Reliability and Intelligent Scheduling**

- Added routing reliability logging and local fallback.
- Implemented execution tracking and persistent execution history.
- Developed task analytics.
- Introduced node reliability scoring and health classification.
- Implemented reliability-aware scheduling using node resource and performance information.

**Week 4 – Task Coordination, Recovery, and Stress Testing**

**Day 19 – Reliability-Aware Scheduling**
- Introduced weighted node selection based on reliability, CPU, RAM, and execution performance.
- Added dead-node and stale-report filtering.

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
- Achieved 200/200 task completion in the stress test.

## 🧪 Testing and Validation

MeshWeaver uses `pytest` for automated testing.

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
```

### Run the Day 24 Stress Test

```bash
python -m day24_wk4.stress_test
```

### Verified Milestone Results

| Milestone | Verified Result |
|---|---|
| Day 22 Recovery | 5 tests passed |
| Day 23 Load-Aware Scheduling | 9 tests passed |
| Day 24 Stress Testing | 4 tests passed |
| Day 24 Task Processing | 200/200 tasks completed |
| Three-Node Integration | Previously verified |
| Remote Execution and Local Fallback | Previously verified |

The full regression suite should be run again after the latest Day 24 changes before reporting an updated overall test count.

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

### 5. Install Dependencies

```bash
pip install -r requirements.txt
```

### 6. Run the Tests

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
| Current Milestone | Day 24 |
| Repository | [Moulya-k-m/MeshWeaver](https://github.com/Moulya-k-m/MeshWeaver) |

---

<div align="center">

### 🕸️ MeshWeaver

**Decentralized Communication · Reliable Routing · Intelligent Scheduling · Fault Tolerance**

*Building a more resilient approach to distributed task processing.*

Developed as part of the Infotact Solutions internship project.

**Week 4 Completed · Day 24**

</div>
