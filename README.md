# MeshWeaver

**A Decentralized Asynchronous Python Task Execution Framework for Peer-to-Peer Distributed Computing**

MeshWeaver is a Python-based distributed computing project developed as part of the **Infotact Internship Program**.

The project focuses on building a decentralized network in which multiple computers (nodes) communicate with one another, share system resources, and participate in distributed task execution.

The main objective is to reduce the workload on individual computers by exploring how computational tasks can be distributed among available nodes.

---

# 1. Project Overview

In traditional computing, a computer or centralized server may handle multiple tasks simultaneously. When the workload increases, performance can decrease.

MeshWeaver explores a peer-to-peer approach where multiple computers can communicate and distribute computational workloads.

### Example

Consider three computers:

- Computer 1 receives a task but is already busy.
- Computer 2 has sufficient available resources.
- Computer 3 is also available.

MeshWeaver aims to identify suitable nodes and distribute tasks across the network rather than depending entirely on Computer 1.

The participating computers are called **nodes**, and they communicate through a decentralized peer-to-peer network.

### Main Objectives

- Establish asynchronous communication between nodes.
- Implement remote Python function execution.
- Provide unique identities to participating nodes.
- Maintain information about known peers.
- Explore decentralized peer discovery using DHT.
- Monitor CPU and memory utilization.
- Develop resource-aware task scheduling.
- Monitor peer availability using heartbeat mechanisms.

---

# 2. Development Progress — Week by Week and Day by Day

## WEEK 1 — Networking and Remote Task Execution

**Focus:** Establishing the foundation for communication between nodes and executing Python functions remotely.

### Day 1 — Project Setup and TCP Communication

**Objective:** Establish the initial networking foundation.

**Work completed:**
- Set up the Python project environment.
- Explored asynchronous programming using `asyncio`.
- Started implementing TCP-based communication.
- Established the initial client-server communication structure.
- Organized the initial project files and Git workflow.

**Concepts learned:**
- What networking means.
- Difference between client and server.
- What IP addresses and ports are.
- How TCP communication works.
- Basics of asynchronous programming.

**Outcome:** Established the initial foundation for communication between Python processes.

### Day 2 — Message Protocol and Communication

**Objective:** Create a structured format for communication.

**Work completed:**
- Implemented a JSON-based message protocol.
- Worked on message framing to identify individual messages during communication.
- Developed communication support for multiple clients.
- Added protocol-related validation and tests.

**Concepts learned:**

- JSON: A format used to exchange structured information.
- Message protocol: Defines how computers understand exchanged messages.
- Message framing: Helps identify where one message ends and another begins.

**Outcome:** Implemented structured message exchange and achieved 8 passing tests.

### Day 3 — Reusable Client and Demonstration

**Objective:** Improve communication functionality and make it reusable.

**Work completed:**
- Developed a reusable client implementation.
- Improved the communication workflow.
- Created a demonstration for client-server interaction.
- Tested communication functionality.
- Improved the existing test coverage.

**Concepts learned:**
- Reusable Python components.
- Client implementation.
- Testing individual modules.
- Demonstrating network communication.

**Outcome:** Improved the client implementation and achieved 10 passing tests.

### Day 4 — Unique Message Identification and Validation

**Objective:** Improve message identification and validation.

**Work completed:**
- Introduced unique message identifiers.
- Improved message validation.
- Worked on handling structured communication data.
- Added tests for message identification and validation.

**Concepts learned:**
- Why every message needs an identifier.
- How validation prevents invalid messages from being processed.
- How UUID-based identifiers help distinguish messages.

**Outcome:** Improved message handling and achieved 15 passing tests.

### Day 5 — Communication Reliability

**Objective:** Improve the reliability of communication.

**Work completed:**
- Added reliability improvements to message handling.
- Worked on timeout handling.
- Improved error handling during communication.
- Added tests for communication failure scenarios.

**Concepts learned:**
- What a timeout is.
- Why network operations may fail.
- Why error handling is important in distributed systems.
- How to handle communication failures.

**Outcome:** Improved communication reliability and achieved 16 passing tests.

### Day 6 — Remote Function Execution

**Objective:** Enable Python functions to execute remotely.

**Work completed:**
- Implemented remote function execution support.
- Worked with Python function serialization.
- Used `cloudpickle` to serialize Python functions and arguments.
- Implemented remote addition and multiplication operations.
- Worked on returning execution results.

**Concepts learned:**
- Serialization and deserialization.
- Remote procedure execution.
- How functions and arguments can be transferred between computers.
- How execution results are returned.

**Outcome:** Established remote execution support for addition and multiplication.

### Day 7 — Remote Execution Verification

**Objective:** Verify the remote execution workflow.

**Work completed:**
- Tested the remote task execution process.
- Verified function execution and result handling.
- Improved the demonstration workflow.
- Reviewed existing implementation and test cases.

**Concepts learned:**
- End-to-end testing.
- Remote execution verification.
- Result handling.
- Debugging communication and execution issues.

**Outcome:** Verified the existing remote execution functionality with 16 passing tests.

### Day 8 — Division Support and Error Handling

**Objective:** Extend remote execution functionality.

**Work completed:**
- Added division support to remote task execution.
- Improved handling of invalid operations.
- Worked on error handling for execution scenarios.
- Updated demonstration functionality.
- Added additional tests.

**Concepts learned:**
- Extending existing functionality.
- Handling division-related errors.
- Testing different execution scenarios.
- Maintaining compatibility with existing features.

**Outcome:** Extended remote execution to support division and achieved 23 passing tests.

### Week 1 Summary

By the end of Week 1, the project had established its basic communication and remote execution foundation.

**Major achievements:**
- TCP-based communication.
- JSON message protocol.
- Multiple client communication.
- Message identification and validation.
- Timeout and error handling.
- Remote addition, multiplication and division.
- 23 passing tests.

---

## WEEK 2 — Node Identity and Peer Management

**Focus:** Organizing participating computers as identifiable nodes and managing peer information.

### Day 9 — Architecture Review and Baseline Testing

**Objective:** Review the existing architecture before extending the project.

**Work completed:**
- Reviewed the existing MeshWeaver architecture.
- Examined the networking and remote execution components.
- Reviewed the existing project structure.
- Performed baseline testing.
- Identified areas for further development and integration.

**Concepts learned:**
- Software architecture.
- Modular project organization.
- Component integration.
- Baseline testing.

**Outcome:** Established a baseline of 23 passing tests and prepared the project for additional node-management functionality.

### Day 10 — Node Identity and Peer Registry

**Objective:** Introduce unique node identification and peer management.

**Work completed:**
- Created `identity.py`.
- Implemented the `NodeIdentity` class.
- Used UUID-based identifiers for nodes.
- Added support for custom node IDs.
- Created `peer.py`.
- Implemented peer information management.
- Integrated node identity and peer registry functionality into the node implementation.

**Concepts learned:**

**Node Identity:** Each participating computer needs a unique identifier so that other computers can distinguish it from the remaining nodes.

**Peer:** Another computer participating in the network.

**Peer Registry:** A structure that maintains information about known computers, similar to maintaining a contact list.

**Outcome:** Integrated node identity and peer management into the project.

### Day 11 — Node Integration and Testing

**Objective:** Verify the new node identity and peer management components.

**Work completed:**
- Tested node identity functionality.
- Verified peer registry operations.
- Checked integration with the existing node implementation.
- Ran the complete automated test suite.
- Updated the development documentation.

**Concepts learned:**
- Integration testing.
- Node lifecycle management.
- Peer information management.
- Automated regression testing.

**Outcome:** Achieved 47 passing tests after integration.

### Week 2 Summary

Major achievements:

- Unique node identification.
- UUID-based identity generation.
- Peer representation.
- Peer registry integration.
- Improved node management.
- Expanded automated testing.

---

## WEEK 3 — Distributed Networking, Resource Monitoring and Scheduling

**Focus:** Extending the project towards resource-aware distributed computing.

### DHT Development

**Objective:** Develop decentralized peer discovery and distributed information management.

**Work completed:**
- Worked on the DHT implementation.
- Developed distributed lookup-related functionality.
- Explored Kademlia-style peer discovery.
- Worked on integrating DHT functionality with the node architecture.

**Concepts learned:**

DHT stands for Distributed Hash Table.

It is a system that distributes information across multiple computers instead of maintaining all information on one central server.

Kademlia is a distributed networking algorithm that helps nodes locate other nodes and information in a peer-to-peer network.

### Resource Monitoring

**Objective:** Monitor the resources available on participating computers.

**Work completed:**
- Added resource monitoring functionality.
- Integrated the `psutil` library.
- Worked on CPU utilization monitoring.
- Worked on memory utilization monitoring.
- Developed resource update functionality.
- Worked on sharing resource information with known peers.

**Concepts learned:**

CPU utilization tells us how much of a computer's processing capacity is being used.

Memory utilization tells us how much RAM is currently being used.

This information can help the framework identify suitable computers for task execution.

### Task Scheduling and Routing

**Objective:** Develop mechanisms to support resource-aware task distribution.

**Work completed:**
- Developed scheduling-related functionality.
- Worked on node resource information integration.
- Improved routing-related components.
- Added and updated scheduling tests.
- Worked on routing integration tests.

**Concepts learned:**

Task scheduling means deciding when and where a task should execute.

Load balancing means distributing workloads across multiple computers to avoid overloading individual nodes.

### Peer Health Monitoring

**Objective:** Monitor the availability of participating nodes.

**Work completed:**
- Worked on heartbeat monitoring.
- Developed periodic peer availability checks.
- Worked on resource update and heartbeat loops.
- Improved error handling in background monitoring operations.

**Concepts learned:**

A heartbeat is a periodic message used to check whether another computer is responding.

If a node stops responding, the system can identify that it may be unavailable and initiate appropriate failure-handling mechanisms.

### Testing and Integration

**Work completed:**
- Added DHT-related tests.
- Added resource monitoring tests.
- Added scheduler tests.
- Added routing integration tests.
- Performed regression testing.
- Fixed implementation and integration issues.

**Outcome:** The latest recorded test run reached 58 passing tests.

### Week 3 Summary

Major areas of development:

- Distributed Hash Table functionality.
- Resource monitoring using `psutil`.
- CPU and memory information.
- Resource updates between peers.
- Scheduling and routing.
- Heartbeat monitoring.
- Automated integration testing.

---

# 3. Technology Stack

| Technology | Purpose |
|---|---|
| Python | Main programming language |
| asyncio | Asynchronous programming |
| TCP | Reliable network communication |
| UDP | Lightweight network communication |
| JSON | Structured message exchange |
| cloudpickle | Python function serialization |
| UUID | Unique node identification |
| psutil | CPU and memory monitoring |
| pytest | Automated testing |
| Git | Version control |
| GitHub | Source code hosting and collaboration |

---

# 4. Project Architecture

MeshWeaver is organized into multiple modules, with each module responsible for a particular part of the system.

| Module | Responsibility |
|---|---|
| `client.py` | Client-side communication |
| `identity.py` | Unique node identity |
| `node.py` | Main node operations |
| `peer.py` | Peer information and management |
| `protocol.py` | Message structure and protocol |
| `serialization.py` | Serialization and deserialization |
| `dht.py` | Distributed hash table functionality |
| `resources.py` | System resource monitoring |
| `scheduler.py` | Task scheduling functionality |

---

# 5. Project Structure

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

# 6. Installation and Setup

### Prerequisites

- Python 3
- Git
- pip

### Step 1: Clone the Repository

```bash
git clone https://github.com/Moulya-k-m/MeshWeaver.git
cd MeshWeaver
```

### Step 2: Create a Virtual Environment

```bash
python -m venv .venv
```

### Step 3: Activate the Environment

**Windows:**

```bash
.venv\Scripts\activate
```

**Linux / macOS:**

```bash
source .venv/bin/activate
```

### Step 4: Install Dependencies

```bash
python -m pip install -r requirements.txt
```

---

# 7. Running Tests

MeshWeaver uses pytest for automated testing.

Execute the following command:

```bash
python -m pytest -v
```

The test suite covers:

- Client communication.
- Node operations.
- Node identity.
- Peer management.
- Message protocol.
- Serialization.
- DHT functionality.
- Resource monitoring.
- Routing integration.
- Task scheduling.

**Latest recorded test result: 58 passed.**

---

# 8. Future Scope

The following areas can be explored and improved as development progresses:

- Advanced resource-aware load balancing.
- Improved fault tolerance.
- Reliable task reassignment after node failures.
- More advanced peer discovery.
- Improved distributed task coordination.
- Secure communication using TLS.
- Digital signatures for message verification.
- A monitoring dashboard using Rich.
- Performance testing across multiple participating computers.

---

# 9. Internship Information

**Project Name:** MeshWeaver  
**Organization:** Infotact  
**Domain:** Python Development  
**Project Type:** Peer-to-Peer Distributed Computing  
**Repository:** [Moulya-k-m / MeshWeaver](https://github.com/Moulya-k-m/MeshWeaver)

The project is developed as part of the Infotact Internship Program, focusing on asynchronous Python programming, networking, distributed systems, remote execution, resource monitoring and task scheduling.

---

**MeshWeaver — Building the Foundation for Decentralized Task Execution.**
