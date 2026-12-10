
# Day 31 – Worker Failure Simulation

## Objective
Simulate worker crashes and execution timeouts in MeshWeaver and verify reliable task recovery.

## Implementation

- Worker crash simulation.
- Recovery of unfinished tasks.
- Execution timeout simulation.
- Task reassignment to available workers.
- Stale claim rejection.
- Retry-limit enforcement.
- Failure history and task-state reporting.

## Existing Modules Reused

- Day 5: TaskStore
- Day 25: TaskTimeoutManager
- Day 27: ClaimSafety
- Day 28: NodeFailureRecovery
- Day 30: Persistent Idempotency Cache

## New Modules

- worker_failure_simulator.py
- test_worker_failure_simulator.py

## Expected Outcome

MeshWeaver should recover unfinished tasks after worker failures, reject stale worker claims, prevent duplicate pending entries, and respect configured retry limits.

## Testing

Run:

```powershell
python -m pytest day31_wk5/ -v
```

Run the complete test suite:

```powershell
python -m pytest -q
```