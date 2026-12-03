# Day 23 - Consecutive Worker Failure Thresholds

## Development Information

| Parameter | Details |
|---|---|
| Project | MeshWeaver |
| Development Day | Day 23 |
| Date | 3 December 2026 |
| Branch | Ameesha |
| Module | Worker Pool and Fault Tolerance |
| Status | Implementation and Testing Completed |

## Objective

Implement configurable consecutive worker failure thresholds
to prevent temporary heartbeat failures from immediately
marking healthy workers as unavailable.

The implementation integrates failure detection with
existing worker monitoring, task scheduling, and exponential
reconnection backoff mechanisms.

## Features Implemented

- Configurable consecutive failure threshold.
- Positive integer configuration validation.
- Per-worker consecutive failure counters.
- Cumulative health failure statistics.
- Temporary heartbeat failure tolerance.
- Suspect worker identification.
- Threshold-based worker exclusion.
- Protection for newly registered unchecked workers.
- Cooldown skip protection.
- Successful heartbeat counter reset.
- Recovery-based backoff reset.
- Extended worker monitoring statistics.
- Compatibility with existing scheduling strategies.

## Configuration

| Parameter | Default | Demo Configuration |
|---|---:|---:|
| Failure threshold | 1 | 3 |
| Initial backoff | 0.5s | 0.2s |
| Maximum backoff | 8.0s | 0.8s |
| Scheduling strategy | Round Robin | Least Loaded |

The default failure threshold remains 1 to preserve
backward compatibility.

## System Workflow

```mermaid
flowchart TD
    A[Worker Health Check] --> B{Cooldown Skip?}
    B -->|Yes| C[Preserve Failure Counters]
    B -->|No| D{Heartbeat Successful?}
    D -->|Yes| E[Reset Consecutive Failures]
    E --> F[Mark Worker Healthy]
    D -->|No| G[Increment Failure Counters]
    G --> H{Threshold Reached or Already Unavailable?}
    H -->|No| I[Preserve Previous Availability]
    H -->|Yes| J[Mark Worker Unavailable]
    J --> K[Apply Reconnection Backoff]
    K --> A
```

## Worker Availability Behaviour

| Condition | Consecutive Failures | Status |
|---|---:|---|
| Successful heartbeat | 0 | Healthy |
| First failed heartbeat | 1 | Suspect |
| Second failed heartbeat | 2 | Suspect |
| Third failed heartbeat | 3 | Unavailable |
| Cooldown skip | 3 | Unavailable |
| Successful recovery | 0 | Healthy |

The above example uses a failure threshold of 3 and a
previously healthy worker.

Suspect workers remain eligible for scheduling until
the configured threshold is reached.

Newly registered workers remain ineligible until a
successful heartbeat confirms availability.

## API Usage

```python
from meshweaver.worker_pool import WorkerPool

pool = WorkerPool(
    strategy="least_loaded",
    failure_threshold=3,
    backoff_initial=0.2,
    backoff_max=0.8,
)
```

### Retrieve Failure Statistics

```python
failure_status = pool.get_failure_status()
```

### Retrieve Monitoring Statistics

```python
monitoring_status = pool.get_monitoring_status()
```

## Failure Metrics

| Metric | Description |
|---|---|
| healthy | Current worker availability |
| consecutive_failures | Consecutive failed health checks |
| total_health_failures | Cumulative failed health checks |
| failure_threshold | Configured failure limit |
| suspect | Previously healthy worker with failures below threshold |

## Extended Monitoring Metrics

| Metric | Description |
|---|---|
| failure_threshold | Configured failure threshold |
| suspect_workers | Number of currently suspect workers |
| total_health_failures | Cumulative failures across registered workers |

## Automated Testing

Created:

`tests/test_failure_threshold.py`

| Test ID | Test Scenario | Result |
|---|---|---|
| FT_01 | Default failure threshold | Passed |
| FT_02 | Custom failure threshold | Passed |
| FT_03 | Invalid threshold validation | Passed |
| FT_04 | Single failure tolerance | Passed |
| FT_05 | Threshold enforcement | Passed |
| FT_06 | Successful heartbeat counter reset | Passed |
| FT_07 | Unchecked worker protection | Passed |
| FT_08 | Cooldown skip protection | Passed |
| FT_09 | Recovery counter reset | Passed |
| FT_10 | Monitoring failure statistics | Passed |

### Regression Testing

```bash
python -m unittest discover -s tests -v
```

### Actual Test Output

```text
Ran 130 tests in 18.948s

OK
```

| Metric | Result |
|---|---:|
| Previous tests | 120 |
| New tests | 10 |
| Total tests | 130 |
| Passed | 130 |
| Failed | 0 |
| Errors | 0 |
| Pass rate | 100% |

## Live Integration Demonstration

Created:

`meshweaver/failure_threshold_demo.py`

Execution command:

```bash
python -m meshweaver.failure_threshold_demo
```

### Phase 1 - Worker Registration

```text
Registered workers: [55281, 55283]
Failure threshold: 3
Initial health: {55281: True, 55283: True}
```

### Phase 2 - Initial Task Execution

```text
Initial results: [1, 4, 9, 16]
```

### Phase 3 - Worker Failure Detection

Worker 55281 was intentionally stopped.

| Health Check | Consecutive Failures | Healthy | Suspect |
|---|---:|---|---|
| First failure | 1 | True | True |
| Second failure | 2 | True | True |
| Third failure | 3 | False | False |

The worker was marked unavailable only after the
third consecutive heartbeat failure.

### Phase 4 - Cooldown Protection

```text
Failures before cooldown: 3
Failures after cooldown: 3
Cooldown does not count as a failure.
```

### Phase 5 - Healthy Worker Execution

```text
Healthy worker results: [25, 36]
```

The remaining healthy worker continued executing tasks.

### Phase 6 - Worker Recovery

```text
Restarted worker: 55281
Recovered health: {55281: True, 55283: True}
```

Recovered worker statistics:

```python
{
    "healthy": True,
    "consecutive_failures": 0,
    "total_health_failures": 3,
    "failure_threshold": 3,
    "suspect": False
}
```

Consecutive failures were reset while cumulative
failure statistics were preserved.

### Phase 7 - Post-Recovery Execution

```text
Post-recovery results: [49, 64, 81, 100]
```

### Phase 8 - Final Worker Statistics

| Worker Port | Assigned | Successful | Failed | Pending |
|---|---:|---:|---:|---:|
| 55281 | 4 | 4 | 0 | 0 |
| 55283 | 6 | 6 | 0 | 0 |
| Total | 10 | 10 | 0 | 0 |

### Final Monitoring Statistics

| Metric | Result |
|---|---:|
| Registered workers | 2 |
| Healthy workers | 2 |
| Suspect workers | 0 |
| Unavailable workers | 0 |
| Unchecked workers | 0 |
| Total health failures | 3 |
| Unavailable events | 1 |
| Recovery events | 1 |
| Monitoring errors | 0 |

Health checks were invoked manually during this demo.
The background monitoring loop was not started.

### Phase 9 - Graceful Shutdown

```text
Total successful tasks: 10

All demonstration assertions passed.

Pool closed: True
Worker shutdown completed.

DAY 23 DEMONSTRATION COMPLETED
```

## Failure Threshold Visualization

```mermaid
xychart-beta
    title "Consecutive Worker Failure Detection"
    x-axis ["Initial", "Failure 1", "Failure 2", "Failure 3", "Cooldown", "Recovery"]
    y-axis "Consecutive Failures" 0 --> 4
    line [0, 1, 2, 3, 3, 0]
    line [3, 3, 3, 3, 3, 3]
```

## Testing Milestone

```mermaid
xychart-beta
    title "Automated Testing Growth"
    x-axis ["Day 18", "Day 19", "Day 20", "Day 21", "Day 22", "Day 23"]
    y-axis "Passed Tests" 0 --> 140
    bar [80, 90, 100, 110, 120, 130]
```

## Files Updated

- `meshweaver/worker_pool.py`
- `meshweaver/failure_threshold_demo.py`
- `tests/test_failure_threshold.py`
- `docs/dec03-progress.md`
- `README.md`

## Current Limitations

- Higher thresholds may delay actual outage detection.
- Suspect workers remain eligible until the threshold is reached.
- Tasks assigned to an actually failed suspect worker may fail.
- The demo avoids task submission during the suspect period.
- Worker processes require external restart.
- Recovery detection depends on health checks.
- Failed tasks are not automatically replayed.
- Live integration testing uses local UDP communication.

## Conclusion

Day 23 introduces configurable consecutive worker failure
thresholds and improved worker availability tracking.

The implementation successfully integrates failure counters,
worker monitoring, scheduling, cooldown protection, and
reconnection backoff.

All 130 automated tests passed, and all 10 live demonstration
tasks completed successfully.

Implementation and testing completed on 3 December 2026.
