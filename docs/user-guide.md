# MeshWeaver - User Guide

**Last Updated:** December 14, 2026

---

## 1. Introduction

MeshWeaver is an asynchronous distributed task broker
prototype for executing trusted Python functions across
multiple localhost worker endpoints.

## 2. Prerequisites

- Python 3
- Git
- PowerShell or a compatible terminal
- Python virtual environment

The project was developed and tested using a Windows
PowerShell environment with Python 3.13.

## 3. Clone the Repository

```powershell
git clone -b Ameesha https://github.com/Moulya-k-m/MeshWeaver.git
cd MeshWeaver
```

## 4. Create a Virtual Environment

```powershell
python -m venv venv
```

## 5. Activate the Virtual Environment

```powershell
.\venv\Scripts\Activate.ps1
```

## 6. Install Dependencies

```powershell
python -m pip install -r requirements.txt
```

## 7. Verify Installation

```powershell
python --version
python -m pip show cloudpickle
```

## 8. Basic Task Execution

```powershell
python -m meshweaver.demo
```

## 9. Multi-Worker Demonstration

```powershell
python -m meshweaver.multi_worker_demo
```

## 10. Automatic Health Monitoring

```powershell
python -m meshweaver.monitoring_demo
```

## 11. Scheduling Strategies

```powershell
python -m meshweaver.scheduling_demo
```

## 12. Exponential Reconnection Backoff

```powershell
python -m meshweaver.backoff_demo
```

## 13. Consecutive Failure Thresholds

```powershell
python -m meshweaver.failure_threshold_demo
```

## 14. Pool-Level Task Cancellation

```powershell
python -m meshweaver.pool_cancellation_demo
```

## 15. Pool-Level Status Queries

```powershell
python -m meshweaver.pool_status_demo
```

## 16. Worker Pool Reliability

```powershell
python -m meshweaver.pool_reliability_demo
```

## 17. Persistent Task History

```powershell
python -m meshweaver.persistence_demo
```

## 18. Automatic Worker Discovery

```powershell
python -m meshweaver.discovery_demo
```

## 19. Performance Benchmarking

```powershell
python -m meshweaver.performance_demo
```

This demonstration executes six benchmark scenarios
and generates docs/performance-results.json.

Running it again replaces the previous JSON results.

Performance values may vary between executions.

## 20. Final Integrated Demonstration

```powershell
python -m meshweaver.final_demo
```

The demonstration verifies:

- Worker initialization.
- Automatic worker discovery.
- Round Robin scheduling.
- Least Loaded scheduling.
- Persistent task history.
- Intentional failure handling.
- Unavailable worker detection.
- Performance verification.
- Persistence reopen.
- Resource cleanup.

## 21. Automated Testing

### Full Regression Suite

```powershell
python -m unittest discover -v
```

### Discovery Tests

```powershell
python -m unittest tests.test_discovery -v
```

### Performance Tests

```powershell
python -m unittest tests.test_performance -v
```

### Persistent Storage Tests

```powershell
python -m unittest tests.test_task_storage -v
```

The latest verified full regression result was:

```text
Ran 190 tests in 22.901s

OK
```

## 22. Recommended Execution Order

```mermaid
flowchart TD
    A[Clone Repository] --> B[Create Virtual Environment]
    B --> C[Activate Environment]
    C --> D[Install Dependencies]
    D --> E[Run Basic Demo]
    E --> F[Run Final Integrated Demo]
    F --> G[Run Automated Tests]
    G --> H[Optional Performance Benchmark]
```

## 23. Troubleshooting

### ModuleNotFoundError: cloudpickle

Activate the virtual environment and install dependencies.

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### Port Already in Use

Another process may be using the requested UDP port.

Select an available port or use port 0 when starting
a worker to request automatic port allocation.

### Worker Health Check Timeout

Verify that the target worker is running and that the
configured port is correct.

Timeout warnings are expected in demonstrations that
intentionally stop a worker.

### No Healthy Workers

Start and register workers, then perform health
verification before submitting tasks.

### PowerShell ParserError

Python source code must be saved in a Python file.

Do not paste raw Python source directly into PowerShell.

### Intentional Task Failure

Some demonstrations deliberately execute failing tasks
to verify exception handling and persistent failure records.

These expected errors are part of the demonstration.

## 24. Security Notice

Only execute trusted Python functions in a controlled
localhost environment.

Do not expose the current prototype to untrusted users
or public networks.

## 25. Documentation References

- [Final Project Report](final-project-report.md)
- [Automatic Worker Discovery](dec14-discovery.md)
- [Performance Results](performance-results.md)
- [Raw Benchmark Results](performance-results.json)

---

**Project:** MeshWeaver

**Documentation Status:** Completed

**Last Updated:** December 14, 2026
