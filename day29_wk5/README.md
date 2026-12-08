# Day 29 – Duplicate Execution Prevention

## Overview

Day 29 introduces duplicate submission protection in MeshWeaver using an idempotency-based duplicate execution guard.

The objective is to prevent repeated task submission requests from creating multiple accepted tasks when they carry the same request ID.

## Implementation

### 1. DuplicateExecutionGuard

File: `duplicate_guard.py`

The `DuplicateExecutionGuard` class:

- Maintains a cache of successful task acceptance responses.
- Uses asynchronous locks to coordinate concurrent requests with the same idempotency key.
- Returns the previously cached response for duplicate submissions.
- Allows rejected or unsuccessful submissions to be retried.
- Validates that idempotency keys are non-empty strings.

### 2. Node Integration

File: `day5_wk1/node.py`

The node integrates the duplicate guard into its request-handling flow.

- Requests with an existing request ID are checked against the guard.
- Forwarded tasks use their task ID as a fallback idempotency key.
- Duplicate requests reuse the original acceptance response.
- Request IDs are propagated when forwarding tasks to another peer.

### 3. Remote Executor Integration

File: `day20_wk4/remote_executor.py`

The RemoteExecutor generates a unique UUID-based request ID for each task submission and includes it in the `SUBMIT_TASK` request.

This allows the receiving node to identify repeated submissions carrying the same request ID.

## Testing

The following scenarios are covered by the Day 29 tests:

1. Duplicate submissions return the same acceptance response.
2. Concurrent duplicate submissions execute the submission operation only once.
3. Different idempotency keys are handled independently.
4. Rejected submissions can be retried.
5. Empty idempotency keys are rejected.
6. Failed submissions are not cached.

## Execution

Run the Day 29 tests:

```bash
python -m pytest day29_wk5/ -v
```

Run the complete regression suite:

```bash
python -m pytest
```

## Limitations

- The duplicate response cache is maintained in memory.
- Cached entries do not survive node restarts.
- The implementation provides duplicate submission protection, not a guarantee of exactly-once execution across distributed failures.
- Each new RemoteExecutor submission call generates a new request ID.

## Outcome

Day 29 adds idempotency-based duplicate submission protection to MeshWeaver while preserving the existing task submission, forwarding, and result retrieval workflows.