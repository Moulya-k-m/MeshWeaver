# 🕸️ MeshWeaver
### Zero-Dependency P2P Async Task Broker

**A Decentralized Task Processing System Built with Python**

![Python](https://img.shields.io/badge/Python-3.x-blue?logo=python)
![Architecture](https://img.shields.io/badge/Architecture-Peer--to--Peer-purple)
![Domain](https://img.shields.io/badge/Domain-Distributed%20Systems-orange)
![Status](https://img.shields.io/badge/Status-Active%20Development-green)

---

## 📌 Overview

**MeshWeaver** is a decentralized peer-to-peer asynchronous task broker developed using Python. It enables multiple independent nodes to discover one another, exchange resource information, distribute tasks, and execute workloads without relying on centralized message brokers such as Redis or RabbitMQ.

The project focuses on building a fault-aware distributed system that combines peer discovery, resource monitoring, intelligent scheduling, remote execution, execution tracking, and failure recovery.

By using node reliability, available resources, execution performance, and current workload information, MeshWeaver aims to make better task distribution decisions across participating nodes.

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

The workload penalty is configurable and capped to ensure that workload information influences scheduling without completely replacing reliability and resource-based decisions.

*Note: The current implementation uses reported active-task counts. Validation under concurrent multi-node workloads remains part of the development roadmap.*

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

These mechanisms help improve task continuity in a distributed environment.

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

MeshWeaver is being developed incrementally, with each milestone introducing and validating additional distributed-system capabilities.

| Development Phase | Focus | Status |
|---|---|---|
| Week 1 | Communication and core node foundations | Completed |
| Week 2 | Peer discovery, routing, and resource coordination | Completed |
| Week 3 | Routing reliability, analytics, and adaptive scheduling | Completed |
| Week 4 | Scheduler integration, distributed execution, and recovery | In Progress |

### Recent Milestones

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

## 🧪 Testing and Validation

MeshWeaver uses `pytest` for automated testing.

Run the complete test suite:

```bash
python -m pytest -v
```

Run individual development test suites:

```bash
python -m pytest day19_wk3 -v
python -m pytest day20_wk4 -v
python -m pytest day21_wk4 -v
python -m pytest day22_wk4 -v
python -m pytest day23_wk4 -v
```

### Previously Verified Results

- **99 tests passed** in the full regression run before Day 23.
- Day 22 recovery tests: 5 passed.
- Three-node integration was previously verified.
- Remote execution and local fallback were previously verified.

*The updated Day 23 implementation and complete regression suite require fresh validation before new test totals can be reported.*

## 🚀 Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/Moulya-k-m/MeshWeaver.git
cd MeshWeaver
```

### 2. Switch to the development branch

```bash
git checkout Navya
```

### 3. Create a virtual environment

```bash
py -m venv .venv
```

### 4. Activate the environment

**Windows PowerShell:**

```powershell
.\.venv\Scripts\Activate.ps1
```

### 5. Install dependencies

```bash
pip install -r requirements.txt
```

### 6. Run the tests

```bash
python -m pytest -v
```

## 🔄 Roadmap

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
- [ ] Multi-node load distribution validation
- [ ] Multi-node recovery validation
- [ ] Larger-scale cluster stress testing
- [ ] Expanded end-to-end integration testing

## 👩‍💻 Project Information

| Detail | Information |
|---|---|
| Project | MeshWeaver |
| Organization | Infotact Solutions |
| Domain | Distributed Systems & Edge Computing |
| Language | Python |
| Architecture | Decentralized Peer-to-Peer |
| Development Branch | Navya |
| Current Milestone | Day 23 |
| Repository | [Moulya-k-m/MeshWeaver](https://github.com/Moulya-k-m/MeshWeaver) |

---

<div align="center">

### 🕸️ MeshWeaver

**Decentralized Communication · Reliable Routing · Intelligent Scheduling**

*Building a more resilient approach to distributed task processing.*

Developed as part of the Infotact Solutions internship project.

**Active Development · Day 23**

</div>