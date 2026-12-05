# 🌐 Day 26 – Multi-Process Network Stress Testing

## 📌 Overview

Day 26 introduces real TCP network stress testing to MeshWeaver.

The objective is to validate authenticated communication between multiple independently running MeshWeaver node processes under concurrent request loads.

Unlike Day 24, which focuses on in-process task processing using multiple workers, Day 26 evaluates actual TCP connections and request-response communication across separate node processes.

## 🎯 Objectives

- Test communication between multiple running node processes.
- Establish authenticated TCP connections.
- Send and receive signed network messages.
- Generate concurrent requests across multiple nodes.
- Measure response times and network throughput.
- Track successful and failed requests.
- Handle unavailable nodes and connection timeouts.
- Validate stress-testing configuration.

## 🏗️ Architecture

```mermaid
flowchart TD
    A[Network Stress Test Runner] --> B[NetworkStressTest]
    B --> C[Concurrency Semaphore]
    C --> D[Node 8001]
    C --> E[Node 8002]
    C --> F[Node 8003]
    C --> G[Other Nodes]
    D --> H[Authenticated TCP Connection]
    E --> H
    F --> H
    G --> H
    H --> I[HELLO Request]
    I --> J[HMAC Verification]
    J --> K[HELLO_ACK Response]
    K --> L[Response Verification]
    L --> M[Metrics Collection]
    M --> N[Performance Report]
```

## ⚙️ Implementation

### 1. Network Stress Tester

Implemented `network_stress_test.py` containing the `NetworkStressTest` class.

The class accepts:

| Parameter | Description |
|---|---|
| `nodes` | List of node host and TCP port pairs |
| `requests_per_node` | Number of requests sent to each node |
| `max_concurrency` | Maximum simultaneous connections |
| `timeout` | Maximum time allowed for network operations |

### 2. Authenticated TCP Communication

Each request follows this workflow:

1. Establish a TCP connection with a configured node.
2. Generate a signed HELLO message.
3. Send the message using the existing TCP framing implementation.
4. Receive the node's response.
5. Verify the HMAC signature.
6. Confirm that the response type is `HELLO_ACK`.
7. Record the response time.
8. Close the connection safely.

The implementation reuses the existing `framing.py` and `security.py` modules from Day 5.

### 3. Concurrency Management

An `asyncio.Semaphore` limits the number of simultaneous network requests.

This allows the stress tester to generate concurrent traffic while controlling connection pressure.

### 4. Metrics Collection

The stress tester records:

- Total requests
- Successful requests
- Failed requests
- Individual response times
- Total execution duration
- Success rate
- Average response time
- Requests per second

### 5. Failure Handling

The implementation handles:

- Connection errors
- Unavailable nodes
- Network timeouts
- Invalid response signatures
- Unexpected response types

Failed requests are recorded without terminating the entire stress test.

## 📁 Project Structure

```text
day26_wk5/
│
├── __init__.py
├── network_stress_test.py
├── test_network_stress_test.py
├── run_network_stress.py
└── README.md
```

## 🧪 Test Configuration

The real network stress test was executed against ten independently running local MeshWeaver node processes.

| Parameter | Value |
|---|---:|
| Number of nodes | 10 |
| TCP ports | 8001–8010 |
| Requests per node | 100 |
| Total requests | 1,000 |
| Maximum concurrency | 50 |
| Connection timeout | 5 seconds |

## 📊 Verified Network Stress Results

<details>
<summary>View actual test results</summary>

| Metric | Result |
|---|---:|
| Total requests | 1,000 |
| Successful requests | 1,000 |
| Failed requests | 0 |
| Success rate | 100% |
| Average response time | 26.16 ms |
| Total duration | 0.633 seconds |
| Requests per second | 1,580.67 |

</details>

**Result: 1,000/1,000 authenticated TCP requests completed successfully.**

## 🧪 Automated Test Coverage

The Day 26 test suite validates:

| Test Case | Expected Behaviour |
|---|---|
| Successful network connections | Valid HELLO_ACK responses |
| Multiple request volumes | Correct request accounting |
| Unavailable node | Failed requests recorded |
| Empty node configuration | ValueError raised |
| Invalid request count | ValueError raised |
| Invalid concurrency | ValueError raised |
| Invalid timeout | ValueError raised |
| Repeated executions | Metrics reset correctly |

**Day 26 automated test result: 9/9 tests passed.**

Run the Day 26 tests:

```powershell
python -m pytest day26_wk5 -v
```

## 🚀 Running the Network Stress Test

### Step 1: Configure the Authentication Secret

```powershell
$env:MESHWEAVER_SECRET = "your-secret-key"
```

Use the same secret for all participating nodes.

### Step 2: Start the Node Processes

Start ten MeshWeaver nodes using TCP ports 8001–8010.

Example:

```powershell
$ports = 8001..8010

foreach ($port in $ports) {
    Start-Process python `
        -ArgumentList "node.py --tcp $port" `
        -WorkingDirectory "$PWD/day5_wk1"
}
```

### Step 3: Run the Stress Tester

From the project root:

```powershell
python day26_wk5\run_network_stress.py
```

### Step 4: View the Results

The script displays the network stress-testing metrics, including request count, success rate, average response time, execution duration, and throughput.

## 🛠️ Technologies Used

| Technology | Purpose |
|---|---|
| Python | Core implementation |
| asyncio | Concurrent network operations |
| TCP | Node communication |
| JSON | Message encoding |
| HMAC-SHA256 | Message authentication |
| TCP Message Framing | Structured message transmission |
| pytest | Automated testing |

## 📌 Day 26 Outcome

Day 26 successfully introduced multi-process network stress testing to MeshWeaver.

The implementation demonstrated:

- Authenticated communication with ten local node processes.
- Concurrent TCP request handling.
- Successful HELLO/HELLO_ACK exchanges.
- Response-time and throughput measurement.
- Failure handling for unavailable nodes.
- Automated validation of network stress-testing behaviour.

**Final verified result: 1,000 successful requests, zero failures, and a 100% success rate.**

*Benchmark scope: These measurements represent authenticated TCP request-response traffic between ten local node processes. They are not a multi-machine benchmark or distributed task-execution throughput measurement.*

---

**Day 26 – Completed**

*MeshWeaver | Distributed Systems & Edge Computing | Infotact Solutions*