# Day 24 - Multi-Worker Stress Testing

## Objective
Validate high-volume task processing, worker distribution, task completion,
and failed-worker task recovery using the existing MeshWeaver TaskStore.

## Implementation
- Submit 200 tasks to the task store.
- Process tasks concurrently using four worker nodes.
- Measure completion count, elapsed time, and throughput.
- Verify that failed-worker tasks can be reassigned.
- Verify that completed tasks are not recovered again.

## Run

python -m pytest day24_wk4 -v

python -m day24_wk4.stress_test

## Scope
This is an in-process multi-worker stress test using the existing TaskStore.
It does not replace a real multi-machine network stress test.
