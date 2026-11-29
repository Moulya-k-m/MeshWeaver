# 🕸️ MeshWeaver
### Zero-Dependency P2P Async Task Broker

**Domain:** Distributed Systems & Edge Computing

MeshWeaver is a decentralized peer-to-peer asynchronous task broker built using Python. It explores distributed communication, peer discovery, resource monitoring, intelligent scheduling, remote task execution, and node reliability without depending on centralized message brokers such as Redis or RabbitMQ.

> **Project Status:** Active Development — Day 20

---

## 📌 Project Overview

MeshWeaver aims to distribute tasks across multiple independent nodes through a peer-to-peer architecture.

The project focuses on:

- UDP/TCP communication and message framing.
- Peer discovery and Kademlia-style routing.
- Resource monitoring and asynchronous gossip.
- Resource-aware and reliability-aware scheduling.
- Remote task execution and local fallback.
- Task tracking, analytics, and node reliability.
- Failure detection and recovery.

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
    F --> G[Task Dispatcher]
    G --> H[Remote Executor]
    G --> I[Local Fallback]
    H --> J[Task Execution]
    I --> J
    J --> K[Execution Tracking]
    K --> L[Persistent History]
    L --> M[Task Analytics]
    L --> N[Node Reliability]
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
| Task execution tracking | Implemented |
| Persistent execution history | Implemented |
| Task analytics | Implemented |
| Node reliability monitoring | Implemented |
| Reliability-aware scheduling | Implemented |
| Scheduler-to-dispatcher integration | Completed |
| Remote task execution | Verified |
| Local execution fallback | Verified |
| Execution tracking in distributed dispatch | Upcoming |
| Task failure recovery and reassignment | Upcoming |
| Larger-scale cluster stress testing | Upcoming |

---

## 📂 Project Structure

```text
MeshWeaver/
│
├── day1_wk1/              # UDP communication
├── day2_wk1/              # TCP communication and framing
├── day3_wk1/              # Peer management and discovery
├── day4_wk1/              # Resource monitoring and scheduling
├── day5_wk1/              # Gossip, security, journal and dashboard
├── day6_wk1/              # Recovery and journal integrity
├── day7_wk1/              # Serialization and remote execution
│
├── day8_wk2/              # Node identity and peer information
├── day9_wk2/              # Routing table
├── day10_wk2/             # Bootstrap and peer discovery
├── day11_wk2/             # FIND_NODE and lookup manager
├── day12_day13_wk2/       # Resource gossip documentation
├── day14_wk2/             # Three-node integration
│
├── day15_wk3/             # Routing reliability
├── day16_wk3/             # Execution tracking
├── day17_wk3/             # Task analytics
├── day18_wk3/             # Node reliability
├── day19_wk3/             # Reliability-aware scheduling
│
├── day20_wk4/             # Scheduler integration and task dispatch
│   ├── scheduler_integration.py
│   ├── task_dispatcher.py
│   ├── remote_executor.py
│   ├── test_task_dispatcher.py
│   └── README.md
│
├── .gitignore
├── README.md
└── requirements.txt
```

---

📂 Daily Development Logs

Explore the implementation, progress, and documentation for each day:

Week 1 — Communication and Core Foundations

Day 1 – UDP Communication

Day 2 – TCP Communication and Message Framing

Day 3 – Peer Management and Discovery

Day 4 – Resource Monitoring and Scheduling

Day 5 – Gossip, Security, Journal and Dashboard

Day 6 – Recovery and Journal Integrity

Day 7 – Serialization and Remote Execution

Week 2 — Peer Discovery and Resource Coordination

Day 8 – Node Identity and Peer Information

Day 9 – Routing Table

Day 10 – Bootstrap and Peer Discovery

Day 11 – FIND_NODE and Lookup Manager

Days 12–13 – Resource Gossip Documentation

Day 14 – Three-Node Integration

Week 3 — Routing Reliability and Distributed Execution

Day 15 – Routing Reliability

Day 16 – Execution Tracking

Day 17 – Task Analytics

Day 18 – Node Reliability

Day 19 – Reliability-Aware Scheduling

Week 4 — Scheduler Integration and Distributed Execution

Day 20 – Scheduler Integration and Task Dispatch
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
| Week 4 | Scheduler integration and distributed execution | In Progress |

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

---

## 🧪 Testing

Run individual test suites:

```powershell
python -m pytest day19_wk3 -v
python -m pytest day20_wk4 -v
```

**Latest regression verification:**
- 84 automated tests passed across individual day folders.
- Day 14 real-cluster integration test passed.
- Day 20 remote execution, integrated dispatch and local fallback were manually verified.
- Day 2 multi-client communication demo passed.

Tests were executed in separate folder-level runs to avoid legacy module-name and import conflicts.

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
- [ ] Integrate execution tracking with distributed task processing
- [ ] Implement task failure recovery and reassignment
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
| Latest Development | Day 20 |
| Repository | [MeshWeaver on GitHub](https://github.com/Moulya-k-m/MeshWeaver) |

---

<div align="center">

### 🕸️ MeshWeaver

**Decentralized Communication • Reliable Routing • Intelligent Scheduling**

Developed as part of the Infotact Solutions internship project.

**Project Status: Active Development**

**Latest Milestone: Day 20**

</div>