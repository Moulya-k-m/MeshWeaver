# Day 25 - Pool-Level Task Status Routing

## Project Information

| Field | Details |
|---|---|
| Project | MeshWeaver |
| Development Day | Day 25 |
| Planned Date | 5 December 2026 |
| Implementation Date | 6 December 2026 |
| Branch | Ameesha |
| Language | Python |
| Status | Implementation and testing completed |

---

## 1. Development Objective

Implement pool-level remote task status routing
to retrieve the lifecycle state of distributed
tasks without manually identifying the assigned
worker or accessing its client connection.

## 2. Existing System

The worker pool previously supported:

- Multi-worker task distribution.
- Round-robin scheduling.
- Least-loaded scheduling.
- Automatic worker health monitoring.
- Exponential reconnection backoff.
- Consecutive worker failure thresholds.
- Tracked task submission.
- UUID-based task identifiers.
- Task-to-worker mapping.
- Pool-level remote cancellation.

However, remote task status queries were available
through individual client connections rather than
a unified worker pool interface.

## 3. Development Activities

- Implemented pool-level query_task_status().
- Reused the existing broker status query protocol.
- Integrated queries with the task routing registry.
- Preserved original client connection identity.
- Supported active and completed tracked submissions.
- Added invalid task identifier validation.
- Added timeout and retry parameter validation.
- Implemented unknown task handling.
- Preserved status query timeout propagation.
- Added closed pool protection.
- Added 10 dedicated automated tests.
- Verified all 150 automated tests.
- Completed live multi-worker UDP integration testing.
- Verified five remote task lifecycle states.

## 4. System Architecture

```mermaid
flowchart TD
    A[Application] --> B[Worker Pool]
    B --> C[Task Status Query]
    C --> D[Task Routing Registry]
    D --> E[Original Client Connection]
    E --> F[UDP Status Request]
    F --> G[Assigned Worker]
    G --> H[Task State Registry]
    H --> I[Status Response]
    I --> E
    E --> B
    B --> A
```

The worker pool identifies the original client
connection associated with a tracked task and
forwards the remote status request.

The worker remains the authoritative source
of its task lifecycle state.

## 5. Task Lifecycle

```mermaid
stateDiagram-v2
    [*] --> SUBMITTED
    SUBMITTED --> QUEUED
    QUEUED --> RUNNING
    QUEUED --> CANCELLED
    RUNNING --> COMPLETED
    RUNNING --> FAILED
    RUNNING --> CANCELLED
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

| State | Description |
|---|---|
| SUBMITTED | Task registered for execution |
| QUEUED | Waiting for execution capacity |
| RUNNING | Task execution in progress |
| COMPLETED | Task executed successfully |
| FAILED | Task execution failed |
| CANCELLED | Task execution cancelled |

The live demonstration verified QUEUED, RUNNING,
COMPLETED, FAILED and CANCELLED states.

SUBMITTED is part of the existing lifecycle but
was not independently captured in this demonstration.

## 6. API Reference

| Method | Purpose |
|---|---|
| submit_tracked() | Submit a task with an exposed task ID |
| get_task_worker() | Retrieve the assigned worker port |
| get_active_task_ids() | Retrieve active tracked task IDs |
| cancel_task() | Cancel a tracked task remotely |
| query_task_status() | Retrieve remote task lifecycle information |

### Status Query Parameters

| Parameter | Default | Description |
|---|---|---|
| task_id | Required | Tracked task identifier |
| timeout | 1.0 | Response timeout in seconds |
| retries | 2 | Number of retries |

### Example Usage

```python
task_id, submission = await pool.submit_tracked(
    slow_square,
    5,
    timeout=8.0,
)

status = await pool.query_task_status(task_id)

print("Task status:", status)

result = await submission

final_status = await pool.query_task_status(task_id)

print("Result:", result)
print("Final status:", final_status)
```

This example assumes an initialized pool with
at least one healthy worker.

An immediate query may return None if the
worker has not registered the submitted task.

## 7. Status Query Workflow

```mermaid
flowchart TD
    A[Status Query] --> B{Valid Parameters?}
    B -->|No| C[Raise ValueError]
    B -->|Yes| D{Pool Open?}
    D -->|No| E[Raise RuntimeError]
    D -->|Yes| F{Known Task Route?}
    F -->|No| G[Return None]
    F -->|Yes| H{Original Client Available?}
    H -->|No| E
    H -->|Yes| I[Send UDP Status Request]
    I --> J[Assigned Worker]
    J --> K[Remote Task State Registry]
    K --> L[Return Status Response]
```

## 8. Error Handling

| Scenario | Behaviour |
|---|---|
| Invalid task ID | ValueError |
| Invalid timeout | ValueError |
| Invalid retry count | ValueError |
| Unknown task route | None |
| Closed worker pool | RuntimeError |
| Original client replaced | RuntimeError |
| Remote response timeout | TimeoutError |
| Valid remote task | Status response |

A None response does not necessarily indicate
that a task never existed. The remote task
may not yet be registered or its history
may no longer be available.

## 9. Automated Testing

| Test Scenario | Result |
|---|---|
| Correct status routing | Passed |
| Running status | Passed |
| Completed status | Passed |
| Failed status | Passed |
| Cancelled status | Passed |
| Unknown task status | Passed |
| Invalid query parameters | Passed |
| Original client protection | Passed |
| Status timeout propagation | Passed |
| Closed pool status query | Passed |

### Dedicated Test Results

```text
Ran 10 tests in 0.159s

OK
```

### Complete Regression Results

```text
Ran 150 tests in 19.270s

OK
```

| Metric | Result |
|---|---:|
| Previous tests | 140 |
| New tests | 10 |
| Total tests | 150 |
| Passed | 150 |
| Failed | 0 |
| Errors | 0 |
| Pass rate | 100% |

## 10. Live Integration Demonstration

Execute:

```bash
python -m meshweaver.pool_status_demo
```

Two local UDP workers were configured with
a concurrency limit of one and a queue
capacity of five.

### Phase 1 - Worker Registration

```text
Registered workers: [63335, 63337]
Initial health: {63335: True, 63337: True}
```

### Phase 2 - Running Task Status

```text
First worker: 63335
First task state: RUNNING

Second worker: 63337
Second task state: RUNNING
```

### Phase 3 - Queued Task Status

```text
Queued worker: 63335
Queued task state: QUEUED
Queued task started_at: None
```

The third task waited for execution capacity
on the first worker.

### Phase 4 - Cancelled Task Status

```text
Cancellation accepted: True
Cancellation response: Task cancelled
Cancelled task state: CANCELLED
```

The cancelled task remained queryable
through its original client connection.

### Phase 5 - Failed Task Status

```text
Expected failure: ValueError: Intentional failure
Failed task state: FAILED
Failure details: ValueError: Intentional failure
```

An intentional execution exception verified
remote failure state and error propagation.

### Phase 6 - Completed Task Status

```text
First task result: 25
First task final state: COMPLETED

Queued task result: 49
Queued task final state: COMPLETED
```

### Phase 7 - Unknown and Invalid Queries

```text
Unknown task status: None
Invalid task ID rejected: Invalid task id
```

### Phase 8 - Post-Query Execution

```text
New task results: [64, 81, 100, 121]
```

Both workers continued accepting tasks
after the status query operations.

### Phase 9 - Final Statistics

| Worker | Assigned | Successful | Unsuccessful | Pending |
|---|---:|---:|---:|---:|
| 63335 | 4 | 4 | 0 | 0 |
| 63337 | 4 | 2 | 2 | 0 |
| Total | 8 | 6 | 2 | 0 |

The two unsuccessful submissions consisted
of one intentional cancellation and one
intentional execution failure.

```mermaid
pie showData
    title Task Execution Outcomes
    "Successful tasks" : 6
    "Intentional cancellation" : 1
    "Intentional execution failure" : 1
```

```mermaid
xychart-beta
    title "Worker Task Distribution"
    x-axis ["Worker 63335", "Worker 63337"]
    y-axis "Tasks" 0 --> 5
    bar [4, 4]
    bar [4, 2]
```

The first series represents assigned tasks.
The second represents successful tasks.

### Verified Remote States

```text
QUEUED
RUNNING
COMPLETED
FAILED
CANCELLED

Remaining active tracked tasks: []

All demonstration assertions passed.
```

### Phase 10 - Graceful Shutdown

```text
Pool closed: True
Worker shutdown completed.

DAY 25 DEMONSTRATION COMPLETED
```

## 11. Development Progress

```mermaid
xychart-beta
    title "Automated Testing Progress"
    x-axis ["Nov 29", "Nov 30", "Dec 1", "Dec 2", "Dec 3", "Dec 4", "Dec 5"]
    y-axis "Passed Tests" 0 --> 150
    bar [90, 100, 110, 120, 130, 140, 150]
```

Dates represent planned development milestones.

## 12. Technical Learning

- Distributed task lifecycle management.
- Remote status query protocols.
- Asynchronous request-response communication.
- Task-to-worker routing.
- Client connection ownership.
- Task state registry integration.
- Remote exception propagation.
- Asyncio synchronization.
- Multi-worker integration testing.
- Regression testing.

## 13. Current Limitations

- Pool-level status queries require tracked submissions.
- Completed task routes remain in pool memory.
- Remote task history is bounded by the worker registry.
- Replaced client connections cannot preserve original task ownership.
- Immediate status queries may precede remote task registration.
- Status queries hold the pool lock during remote communication.
- Slow queries may temporarily delay scheduling and health checks.
- Task status is not persisted across worker restarts.
- Automatic cross-worker task replay is not implemented.
- Live integration testing uses localhost UDP communication.

## 14. Files Created and Updated

| File | Action |
|---|---|
| meshweaver/worker_pool.py | Updated |
| meshweaver/pool_status_demo.py | Created |
| tests/test_pool_status.py | Created |
| docs/dec05-progress.md | Created |
| README.md | Updated |

## 15. Next Development Milestone

Day 26 - Worker Pool Reliability and Integration Testing

Planned activities:

- Implement bounded task routing history.
- Protect active task routes from history eviction.
- Improve task route cleanup.
- Verify concurrent cancellation and status queries.
- Verify worker recovery integration.
- Add dedicated reliability tests.
- Complete multi-worker integration demonstration.

Target: 160 automated tests.

## 16. Conclusion

Pool-level task status routing was successfully
implemented and verified.

Applications can now retrieve remote task states
through a unified worker pool interface while
preserving original client connection ownership.

All 150 automated tests passed. The live
demonstration verified five remote lifecycle
states and all eight expected task outcomes.

**Development Status: Implementation and Testing Completed**
