# 🕸️ MeshWeaver
### Zero-Dependency P2P Async Task Broker

**Domain:** Distributed Systems & Edge Computing

MeshWeaver is a decentralized peer-to-peer asynchronous task broker built using Python. It explores distributed communication, peer discovery, resource monitoring, intelligent scheduling, remote task execution, and node reliability without depending on centralized message brokers such as Redis or RabbitMQ.

> **Project Status:** Active Development — Day 22

---

## 📌 Project Overview

MeshWeaver aims to distribute tasks across multiple independent nodes through a peer-to-peer architecture.

The project focuses on:

- UDP/TCP communication and message framing.
- Peer discovery and Kademlia-style routing.
- Resource monitoring and asynchronous gossip.
- Resource-aware and reliability-aware scheduling.
- Remote task execution and local fallback.
- Persistent task execution tracking and analytics.
- Node reliability monitoring.
- Failure detection and bounded task recovery.

Components are developed incrementally and validated through automated tests and integration experiments.

---

## 🛠️ Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core development |
| asyncio | Asynchronous communication |
| UDP / TCP | Network communication |
| JSON | Message encoding |
| cloudpickle | Function serialization |
| HMAC-SHA256 | Message authentication |
| SHA-1 | Node identifiers |
| JSONL | Persistent execution and routing logs |
| pytest | Automated testing |
| Git & GitHub | Version control |

---

## 🏗️ System Architecture

```mermaid
flowchart TD
    A[Peer Nodes] --> B[Peer Discovery]
    B --> C[Routing and Peer Management]
    C --> D[Resource Monitoring]
    D --> E[Resource Gossip]
    E --> F[Reliability-Aware Scheduler]
    F --> G[Scheduler Integration]
    G --> H[Task Dispatcher]
    H --> I[Remote Executor]
    H --> J[Local Fallback]
    I --> K[Task Execution]
    J --> K
    K --> L[Execution Tracking]
    L --> M[Persistent History]
    M --> N[Task Analytics]
    M --> O[Node Reliability]
    O --> F
    P[Node Failure Detection] --> Q[Bounded Task Recovery]
    Q --> R[Task Reassignment]
    R --> H
```

---

## ✨ Implemented Features

| Feature | Status |
|---|---|
| UDP and TCP communication | Completed |
| TCP message framing | Completed |
| Node identity and peer management | Completed |
| Bootstrap-based peer discovery | Completed |
| Kademlia-style routing and FIND_NODE | Completed |
| CPU and RAM monitoring | Completed |
| Asynchronous resource gossip | Completed |
| Authenticated resource reports | Completed |
| Stale report validation | Completed |
| Dead-peer detection and cleanup | Completed |
| Three-node integration testing | Completed |
| Routing decision logging | Completed |
| Failed-forwarding local fallback | Completed |
| Task execution tracking | Completed |
| Persistent execution history | Completed |
| Task analytics | Completed |
| Node reliability monitoring | Completed |
| Reliability-aware scheduling | Completed |
| Scheduler-to-dispatcher integration | Completed |
| Remote task execution | Verified |
| Local execution fallback | Verified |
| Execution tracking in distributed dispatch | Completed |
| Unified coordinator integration | Completed |
| Historical reliability refresh | Implemented |
| Bounded failed-node task recovery | Completed |
| Retry limit enforcement | Completed |
| Task reassignment after node failure | Implemented |
| Larger-scale cluster stress testing | Upcoming |

---

## 📂 Project Structure

```text
MeshWeaver/
│
├── day1_wk1/                  # UDP communication
├── day2_wk1/                  # TCP communication and framing
├── day3_wk1/                  # Peer management and discovery
├── day4_wk1/                  # Resource monitoring and scheduling
├── day5_wk1/                  # Gossip, security, journal and dashboard
├── day6_wk1/                  # Recovery and journal integrity
├── day7_wk1/                  # Serialization and remote execution
│
├── day8_wk2/                  # Node identity and peer information
├── day9_wk2/                  # Routing table
├── day10_wk2/                 # Bootstrap and peer discovery
├── day11_wk2/                 # FIND_NODE and lookup manager
├── day12_day13_wk2/           # Resource gossip documentation
├── day14_wk2/                 # Three-node integration
│
├── day15_wk3/                 # Routing reliability
├── day16_wk3/                 # Execution tracking
├── day17_wk3/                 # Task analytics
├── day18_wk3/                 # Node reliability
├── day19_wk3/                 # Reliability-aware scheduling
│
├── day20_wk4/                 # Scheduler integration and task dispatch
│   ├── scheduler_integration.py
│   ├── task_dispatcher.py
│   ├── remote_executor.py
│   ├── test_task_dispatcher.py
│   └── README.md
│
├── day21_wk4/                 # Execution tracking and coordinator
│   ├── coordinator.py
│   ├── test_coordinator.py
│   └── test_execution_tracking.py
│
├── day22_wk4/                 # Bounded failed-node task recovery
│   └── test_day22_recovery.py
│
├── .gitignore
├── README.md
└── requirements.txt
```

**Additional modified components:**

- `day16_wk3/execution_tracker.py` — extended execution event tracking.
- `day20_wk4/task_dispatcher.py` — integrated persistent execution tracking.
- `day5_wk1/task_store.py` — implemented bounded recovery and retry enforcement for tasks assigned to failed nodes.

---

## 🚀 Installation and Setup

### 1. Clone the repository

```powershell
git clone https://github.com/Moulya-k-m/MeshWeaver.git
cd MeshWeaver
```

### 2. Switch to the development branch

```powershell
git checkout Navya
```

### 3. Create and activate a virtual environment

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```powershell
pip install -r requirements.txt
```

---

## 📅 Development Progress

| Week | Focus | Progress |
|---|---|---|
| Week 1 | Communication and core node foundations | Completed |
| Week 2 | Peer discovery, routing and resource coordination | Completed |
| Week 3 | Routing reliability, analytics and adaptive scheduling | Completed |
| Week 4 | Scheduler integration, distributed execution and recovery | In Progress |

### Latest Milestones

**Day 18 – Node Reliability Monitoring**

- Historical success-rate calculation.
- Node health classification.
- Reliability reports and ranking.

**Day 19 – Reliability-Aware Scheduling**

- Weighted scheduling using reliability, CPU, RAM and execution performance.
- Dead-node and stale-report exclusion.
- Explainable node selection.

**Day 20 – Live Scheduler Integration and Remote Task Dispatch**

- Connected reliability-aware scheduling to peer information.
- Added fresh resource-report validation.
- Implemented task dispatching and remote execution.
- Added local fallback when no eligible remote node is available.
- Verified remote execution and the integrated dispatch pipeline.

**Day 21 – Execution Tracking and Coordinator Integration**

- Integrated `ExecutionTracker` with `TaskDispatcher`.
- Added tracking for task submission, assignment, completion and failure.
- Recorded execution duration and execution mode.
- Added persistent execution history using JSONL.
- Implemented `MeshWeaverCoordinator` to connect scheduling, dispatching and reliability tracking.
- Connected historical execution information with node reliability analysis.
- Added coordinator and execution tracking integration tests.
- Verified execution history persistence across restarts.

**Day 22 – Bounded Failed-Node Task Recovery**

- Improved task recovery using the existing `TaskStore.requeue_from()` mechanism.
- Identified tasks remaining in the `RUNNING` state on failed nodes.
- Requeued eligible tasks so that another node could claim them.
- Introduced retry counter management during recovery.
- Enforced maximum retry limits to prevent unlimited recovery attempts.
- Marked tasks as `FAILED` when the retry limit was exhausted.
- Ensured completed tasks and tasks assigned to other nodes were not affected.
- Added automated tests for recovery, reassignment, retry limits and recovery exclusions.
- Verified the complete project regression suite with 99 passing tests.

---

## 🧪 Testing

Run individual test suites:

```powershell
python -m pytest day19_wk3 -v
python -m pytest day20_wk4 -v
python -m pytest day21_wk4 -v
python -m pytest day22_wk4 -v
```

Run the complete project test suite:

```powershell
python -m pytest -v
```

### Latest Testing Results

**Full Project Regression: 99 Tests Passed**

- Day 22 recovery tests: 5 passed.
- Complete project regression suite: 99 passed.
- Day 14 real-cluster integration test: previously verified.
- Day 20 remote execution, integrated dispatch and local fallback: manually verified.

All 99 tests passed successfully in the latest full regression run.

Tests were executed using the project's Python virtual environment.

---

## 🔄 Development Roadmap

- [x] UDP/TCP communication and message framing
- [x] Peer discovery and routing
- [x] Resource monitoring and gossip
- [x] Authenticated resource reports
- [x] Three-node integration testing
- [x] Routing reliability and local fallback
- [x] Task execution tracking and persistent history
- [x] Task analytics and node reliability
- [x] Reliability-aware scheduling
- [x] Scheduler integration and remote task dispatch
- [x] Integrate execution tracking with distributed task processing
- [x] Introduce unified coordinator integration
- [x] Implement bounded failed-node task recovery
- [x] Enforce retry limits during task recovery
- [ ] Validate recovery across multiple live nodes
- [ ] Validate scheduling across multiple live nodes
- [ ] Perform larger-scale stress testing
- [ ] Expand end-to-end integration testing

---

## 👩‍💻 Development Information

| Information | Details |
|---|---|
| Project | MeshWeaver |
| Organization | Infotact Solutions |
| Domain | Distributed Systems & Edge Computing |
| Language | Python |
| Architecture | Peer-to-Peer |
| Development Branch | Navya |
| Latest Development | Day 22 |
| Repository | [MeshWeaver on GitHub](https://github.com/Moulya-k-m/MeshWeaver) |

---

<div align="center">

### 🕸️ MeshWeaver

**Decentralized Communication • Reliable Routing • Intelligent Scheduling**

Developed as part of the Infotact Solutions internship project.

**Project Status: Active Development**

**Latest Milestone: Day 22**

</div>