# Day 25 – Distributed Task Timeout & Retry Management

## Objective
Implement timeout handling for distributed task execution so that tasks assigned to workers do not remain stuck in the `RUNNING` state indefinitely.

## Key Features

- **Timeout detection:** Identifies tasks that exceed their allowed execution time.
- **Automatic requeueing:** Moves eligible timed-out tasks back to the pending queue.
- **Task reassignment:** Allows another available worker to claim a requeued task.
- **Retry management:** Enforces the maximum retry limit to prevent infinite retries.
- **Completion protection:** Ensures completed tasks are not requeued.
- **Timeout validation:** Rejects invalid timeout configurations.

## Workflow

1. A worker claims a task and begins execution.
2. The task remains in the `RUNNING` state while executing.
3. If execution exceeds the configured timeout, the task is identified as timed out.
4. The task is requeued if it is eligible for another attempt.
5. Another worker can claim the requeued task.
6. The maximum retry limit prevents endless re-execution.

## Test Results

Run the Day 25 tests:

```powershell
python -m pytest day25_wk4 -v
```

**Result: 6 passed**

| Test case | Result |
|---|---|
| Timed-out task is requeued | PASS