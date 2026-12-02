# MeshWeaver

**A Decentralized Asynchronous Python Task Execution Framework for Peer-to-Peer Distributed Computing**

MeshWeaver is a Python-based distributed task execution framework developed as part of the **Infotact Internship Program**. It explores how multiple independent computers (nodes) can communicate, discover one another, share resources, and execute tasks across a decentralized peer-to-peer network.

Instead of depending on a single central server, MeshWeaver aims to distribute workloads among available nodes, enabling more flexible and fault-tolerant task execution.

---

## 1. Problem Statement

In traditional computing environments, tasks are often executed on a single machine or managed through a centralized server.

When that machine becomes overloaded, task execution can slow down, resulting in inefficient resource utilization.

MeshWeaver addresses this challenge by exploring a decentralized approach in which:

- Multiple computers participate as independent nodes.
- Nodes communicate asynchronously with one another.
- Tasks can be distributed across available peers.
- Resource information helps guide task allocation.
- Peer monitoring helps detect unavailable nodes.

## 2. How MeshWeaver Works

Consider a simple scenario:

1. Computer 1 receives a task but is already handling multiple workloads.
2. MeshWeaver can use information about other participating nodes to identify potential execution resources.
3. The task can be assigned to another suitable node.
4. That node executes the task and returns the result.
5. The requesting node receives the execution response.

The overall objective is to make distributed computing more efficient by utilizing the resources of multiple computers.

## 3. Key Features

### Asynchronous Networking
- Uses Python's `asyncio` for asynchronous operations.
- Supports TCP-based communication between nodes.
- Explores UDP-based communication for peer discovery and distributed networking.

### Remote Task Execution
- Supports serialization of Python functions and their arguments.
- Uses `cloudpickle` for function serialization.
- Enables remote execution and result handling.

### Node Identity and Peer Management
- Provides unique node identities.
- Maintains a registry of known peers.
- Supports peer information management and communication.

### Distributed Hash Table (DHT)
- Implements DHT-related functionality for decentralized peer discovery and information management.
- Explores Kademlia-style distributed lookup concepts.

### Resource Monitoring
- Monitors system resource utilization.
- Uses resource information to support workload distribution.
- Shares resource updates between known peers.

### Task Scheduling and Load Distribution
- Develops scheduling mechanisms for distributed task execution.
- Uses resource availability and node information to support task allocation.

### Peer Health Monitoring
- Implements heartbeat-based peer monitoring.
- Helps identify unavailable peers.
- Supports maintaining information about active network participants.

---

## 4. Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core development |
| asyncio | Asynchronous programming |
| TCP / UDP | Network communication |
| cloudpickle | Function serialization |
| psutil | System resource monitoring |
| pytest | Automated testing |
| Git & GitHub | Version control and collaboration |

---

## 5. Project Structure

```text
MeshWeaver/
│
├── meshweaver/
│   ├── __init__.py
│   ├── client.py
│   ├── identity.py
│   ├── node.py
│   ├── peer.py
│   ├── protocol.py
│   ├── serialization.py
│   ├── dht.py
│   ├── resources.py
│   └── scheduler.py
│
├── tests/
│   ├── test_client.py
│   ├── test_identity.py
│   ├── test_mesh_node.py
│   ├── test_node.py
│   ├── test_peer.py
│   ├── test_protocol.py
│   ├── test_serialization.py
│   ├── test_dht.py
│   ├── test_resources.py
│   ├── test_routing_integration.py
│   └── test_scheduler.py
│
├── examples/
│
├── DEVELOPMENT_LOG.md
├── requirements.txt
└── README.md
```

---

## 6. Installation and Setup

### Prerequisites

- Python 3
- Git
- pip

### Clone the Repository

```bash
git clone https://github.com/Moulya-k-m/MeshWeaver.git
cd MeshWeaver
```

### Create a Virtual Environment

```bash
python -m venv .venv
```

Activate it:

**Windows:**
```bash
.venv\Scripts\activate
```

**Linux / macOS:**
```bash
source .venv/bin/activate
```

### Install Dependencies

```bash
python -m pip install -r requirements.txt
```

---

## 7. Running Tests

MeshWeaver uses `pytest` for automated testing.

Run the complete test suite:

```bash
python -m pytest -v
```

The test suite covers different components, including:

- Network communication
- Message protocol and serialization
- Node identity and peer management
- Distributed hash table functionality
- Resource monitoring
- Task scheduling
- Routing integration

**Latest recorded test result: 58 tests passed.**

---

## 8. Development Progress

MeshWeaver is being developed incrementally, with each development phase introducing and testing additional distributed computing capabilities.

| Phase | Development Focus |
|---|---|
| Week 1 | Networking foundation and remote execution |
| Week 2 | Node identity, peer management and communication improvements |
| Week 3 | DHT, resource monitoring and scheduling improvements |
| Ongoing | Integration, testing, optimization and further development |

For detailed development updates, refer to [`DEVELOPMENT_LOG.md`](DEVELOPMENT_LOG.md).

---

## 9. Future Scope

Potential areas for further development include:

- More advanced load-balancing strategies.
- Improved fault tolerance and task reassignment.
- Enhanced peer discovery and network scalability.
- Improved distributed task coordination.
- Performance evaluation across multiple nodes.
- End-to-end testing of distributed execution.

---

## 10. Internship

**Project:** MeshWeaver  
**Organization:** Infotact  
**Domain:** Python Development  
**Repository:** [GitHub - MeshWeaver](https://github.com/Moulya-k-m/MeshWeaver)

Developed as part of the Infotact Internship Program, focusing on asynchronous Python programming, peer-to-peer networking, distributed systems, resource monitoring and task scheduling.

---

*MeshWeaver — Exploring Decentralized Computing Through Python.*
