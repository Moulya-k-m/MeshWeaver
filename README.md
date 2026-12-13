# 🕸️ MeshWeaver
### Zero-Dependency P2P Async Task Broker

**A decentralized, fault-tolerant task processing system built using Python.**

MeshWeaver is a peer-to-peer asynchronous task broker designed to distribute workloads across multiple nodes without relying on centralized message brokers such as Redis or RabbitMQ.

It combines decentralized peer discovery, resource-aware scheduling, distributed task execution, fault detection, recovery, and secure communication to create a resilient distributed computing environment.

---

## 📌 Table of Contents

1. [Project Overview](#-project-overview)
2. [Problem Statement](#-problem-statement)
3. [System Architecture](#-system-architecture)
4. [Core Features](#-core-features)
5. [Task Execution Workflow](#-task-execution-workflow)
6. [Reliability and Fault Tolerance](#-reliability-and-fault-tolerance)
7. [Security and Data Persistence](#-security-and-data-persistence)
8. [Performance and Testing](#-performance-and-testing)
9. [Technology Stack](#-technology-stack)
10. [Project Structure](#-project-structure)
11. [Installation and Setup](#-installation-and-setup)
12. [Running Tests](#-running-tests)
13. [Design Considerations and Limitations](#-design-considerations-and-limitations)
14. [Future Scope](#-future-scope)
15. [Project Information](#-project-information)

---

## 🚀 Project Overview

Traditional task processing systems often depend on centralized infrastructure to manage task distribution and execution. This can introduce bottlenecks and create single points of failure.

MeshWeaver explores a decentralized alternative in which multiple nodes communicate directly, discover one another, exchange resource information, and distribute tasks across the network.

The system is designed around three major principles:

- **Decentralization:** Nodes communicate through a peer-to-peer network.
- **Reliability:** Failed or unresponsive workers can be detected and handled.
- **Security:** Task-related communication is protected through message authentication and replay prevention.

The project was developed incrementally, with individual development milestones and corresponding documentation maintained in their respective folders.

## 🎯 Problem Statement

To design and implement a lightweight distributed task broker that enables multiple independent nodes to communicate and execute asynchronous tasks without depending on external centralized message-broker infrastructure.

The system aims to provide:

- Decentralized node discovery and communication.
- Efficient task allocation based on worker resources and reliability.
- Fault detection and task recovery.
- Protection against duplicate execution and replayed messages.
- Persistent task and network state across restarts.

---

## 🏗️ System Architecture

MeshWeaver follows a peer-to-peer architecture in which participating nodes communicate directly over the network.

```mermaid
flowchart TD
    A[Node Initialization] --> B[Peer Discovery]
    B --> C[Kademlia Routing]
    C --> D[Resource Monitoring]
    D --> E[Resource Gossip]
    E --> F[Task Scheduling]
    F --> G[Task Coordinator]
    G --> H[Remote Executor]
    H --> I[Worker Node]
    I --> J[Task Result]
    J --> K[Result Verification]
    K --> L[Persistent Journal]

    M[Failure Detection] --> N[Recovery Manager]
    N --> F

    O[HMAC Authentication] --> H
    P[Replay Protection] --> H
```

### Major Components

| Component | Responsibility |
|---|---|
| Peer Discovery | Discovers and connects participating nodes. |
| Kademlia Routing | Maintains decentralized node lookup and routing information. |
| Resource Monitoring | Tracks worker resource availability and performance. |
| Gossip Protocol | Shares node resource information across the network. |
| Scheduler | Selects suitable workers for task execution. |
| Task Coordinator | Tracks task assignment and execution state. |
| Remote Executor | Handles remote task submission and result retrieval. |
| Failure Detection | Identifies unresponsive or failed nodes. |
| Recovery Manager | Handles recovery and retry-related operations. |
| Persistent Journal | Stores important execution and replay-protection information. |

---

## ⚙️ Core Features

### 1. Peer-to-Peer Networking

- UDP-based node discovery and heartbeat communication.
- TCP-based communication with message framing.
- Peer health monitoring using ALIVE, SUSPECT, and DEAD states.
- Gossip-based sharing of network information.
- Multi-node communication without a centralized broker.

### 2. Decentralized Node Discovery

- 160-bit Kademlia node identifiers.
- XOR distance calculation.
- K-bucket routing tables.
- Bootstrap-based network joining.
- FIND_NODE requests and distributed lookup management.

### 3. Resource-Aware Task Scheduling

Workers share resource information, allowing the scheduler to make informed task-placement decisions.

The scheduling system considers:

- Worker reliability.
- CPU utilization.
- RAM utilization.
- Historical execution performance.
- Active task load.

The scheduler uses a weighted scoring approach:

| Scheduling Factor | Weight |
|---|---:|
| Reliability | 0.50 |
| CPU Utilization | 0.25 |
| RAM Utilization | 0.15 |
| Performance | 0.10 |

A load penalty is also incorporated to discourage assigning excessive work to already-busy workers.

### 4. Distributed Task Execution

- Remote task submission.
- Task result retrieval.
- Coordinator-based execution tracking.
- Signed task responses.
- Claim-based execution ownership.
- Duplicate completion prevention.
- Timeout and retry handling.

### 5. Monitoring and Analytics

- Execution history tracking.
- Scheduler and routing logs.
- Worker performance analytics.
- Resource and health monitoring.
- Health classification based on configured thresholds.

### 6. Fault Tolerance

- Peer failure detection.
- Dead-node cleanup.
- Worker failure simulation.
- Bounded task recovery.
- Timeout management.
- Stale task-claim invalidation.
- Persistent recovery-related information.

---

## 🔄 Task Execution Workflow

The general task execution process follows these stages:

1. A node joins the peer-to-peer network.
2. The node discovers other available peers.
3. Resource information is exchanged through gossip.
4. A task is submitted to the task coordinator.
5. The scheduler evaluates available workers.
6. A suitable worker is selected.
7. The task is assigned with a unique claim identifier.
8. The remote executor submits the task.
9. The worker processes the task and returns the result.
10. The coordinator verifies the completion and updates the execution state.
11. Relevant execution information is recorded in persistent storage.

---

## 🛡️ Reliability and Fault Tolerance

MeshWeaver incorporates multiple mechanisms to improve execution reliability.

**Task Claim Safety**
- Unique claim identifiers for task ownership.
- Validation of worker identity.
- Rejection of stale or unauthorized completion attempts.
- Prevention of duplicate task completion.

**Idempotency**
- Duplicate request detection.
- Persistent idempotency information.
- Request deduplication to avoid unnecessary repeated execution.

**Failure Recovery**
- Worker failure simulation.
- Timeout-based failure handling.
- Retry mechanisms.
- Stale claim invalidation.
- Recovery tracking and reporting.

These mechanisms help maintain consistent task execution even when individual workers become unavailable.

---

## 🔐 Security and Data Persistence

### Message Authentication

MeshWeaver uses HMAC-based message authentication to verify the integrity and authenticity of supported network messages.

### Replay Protection

The replay-protection mechanism includes:

- Unique message identifiers.
- Timestamp validation.
- Configurable message freshness checks.
- TTL-based replay tracking.
- Thread-safe replay detection.
- Persistent replay journals.
- Restoration of replay-protection state after restart.

### Persistent Storage

Important system information is stored using JSONL-based journals.

Persistence is used for:

- Task execution records.
- Execution history.
- Idempotency information.
- Replay-protection records.
- Recovery-related state.

This allows selected system state to survive process restarts.

---

## 📊 Performance and Testing

MeshWeaver was evaluated through automated tests, multi-node experiments, and workload simulations.

### Recorded Performance Results

| Experiment | Configuration | Result |
|---|---|---|
| Distributed Task Execution | 200 tasks across 4 workers | 50 tasks per worker |
| Task Processing Benchmark | 200 tasks | 0.1125 seconds |
| Measured Task Throughput | 200-task benchmark | 1,777.32 tasks/second |
| TCP Communication Stress Test | 10 nodes, 1,000 requests | 100% success |
| Average TCP Response Time | 1,000 requests | 26.16 ms |
| Total TCP Stress Test Duration | 1,000 requests | 0.633 seconds |
| Measured TCP Throughput | 1,000 requests | 1,580.67 requests/second |

*Note: These are results from the recorded local benchmark and stress-test configurations. They should not be interpreted as multi-machine production benchmark results.*

### Automated Testing

The project includes tests covering:

- Network communication.
- Peer discovery and routing.
- Resource gossip.
- Scheduling decisions.
- Remote task execution.
- Task ownership and claim validation.
- Duplicate execution prevention.
- Worker failure and recovery.
- Timeout and retry behavior.
- Message authentication.
- Replay protection.
- Persistent state restoration.

**Latest recorded full test-suite result:**

- Total tests passed: **172**
- Execution time: **20.50 seconds**
- Command: `python -m pytest -q`

---

## 💻 Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core implementation |
| UDP | Discovery and heartbeat communication |
| TCP | Reliable node-to-node communication |
| Kademlia | Decentralized routing and lookup |
| HMAC | Message authentication |
| JSON / JSONL | Data serialization and persistence |
| Cloudpickle | Python object serialization |
| Threading | Concurrent operations |
| Pytest | Automated testing |
| Git and GitHub | Version control and collaboration |

---

## 📁 Project Structure

The repository is organized into milestone-wise development folders, with individual README files documenting the work completed in each milestone.

```text
MeshWeaver/
│
├── day1_wk1/
├── day2_wk1/
├── day3_wk1/
├── ...
├── day33_wk6/
│
├── data/
│
├── audit_logs/
│
├── day15_wk3/
│   └── routing_logs/
│
├── requirements.txt
├── README.md
└── .gitignore
```

*The above is a simplified representation of the repository. Each milestone folder contains its respective implementation, tests, and README documentation.*

---

## 🛠️ Installation and Setup

### Prerequisites

- Python 3.10 or later (use a version compatible with the project's dependencies).
- Git.
- Windows, Linux, or macOS.

### 1. Clone the Repository

```bash
git clone https://github.com/Moulya-k-m/MeshWeaver.git
```

### 2. Navigate to the Project Directory

```bash
cd MeshWeaver
```

### 3. Create a Virtual Environment

```bash
python -m venv .venv
```

### 4. Activate the Virtual Environment

**Windows PowerShell:**

```powershell
.venv\Scripts\Activate.ps1
```

**Linux / macOS:**

```bash
source .venv/bin/activate
```

### 5. Install Dependencies

```bash
pip install -r requirements.txt
```

---

## 🧪 Running Tests

To execute the complete automated test suite:

```bash
python -m pytest -q
```

To run tests with detailed output:

```bash
python -m pytest -v
```

To run tests for a specific milestone folder:

```bash
python -m pytest day33_wk6/ -v
```

*Run the tests in the appropriate project environment. Network and multi-node experiments may require their respective configurations and ports.*

---

## ⚖️ Design Considerations and Limitations

MeshWeaver is an academic and engineering project focused on exploring distributed systems concepts through a practical implementation.

Some important considerations:

- Nodes must be able to communicate over the configured network.
- Firewall rules and port availability can affect multi-node communication.
- Network partitions and simultaneous worker failures can introduce recovery complexity.
- Performance results depend on the local machine and test configuration.
- Persistent journals require appropriate management as their data grows.
- The project has not been presented as a production-hardened distributed infrastructure platform.

---

## 🔮 Future Scope

Potential directions for further development include:

- Multi-machine deployment and benchmarking.
- Advanced distributed consensus and coordination mechanisms.
- Improved load-balancing strategies.
- Expanded observability and monitoring dashboards.
- More comprehensive security testing.
- Large-scale network experiments.
- Containerized deployment and orchestration.

---

## 📚 Project Information

**Project Name:** MeshWeaver

**Project Title:** Zero-Dependency P2P Async Task Broker

**Domain:** Distributed Systems and Edge Computing

**Primary Language:** Python

**Development Repository:** [Moulya-k-m/MeshWeaver](https://github.com/Moulya-k-m/MeshWeaver)

**Development Branch:** `Navya`

**Development Documentation:** Individual milestone README files are maintained within their respective project folders.

---

### Built with Python | Focused on Decentralization, Reliability, and Distributed Computing.

