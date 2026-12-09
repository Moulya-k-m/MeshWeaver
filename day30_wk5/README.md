# Day 30 – Persistent Idempotency Cache

## Objective
Extend the Day 29 duplicate execution guard by introducing persistent storage for idempotency results. This ensures that duplicate task submissions remain protected even after a node restart.

## Implementation
- Extended `DuplicateExecutionGuard` to accept a journal file path.
- Added JSONL-based persistent storage for accepted task responses.
- Added automatic cache restoration when the guard is initialized.
- Persisted successful `TASK_ACCEPTED` responses before updating the in-memory cache.
- Ensured rejected responses and failed submissions are not cached.
- Used per-key asynchronous locks to prevent concurrent duplicate submissions.

## Integration
The duplicate execution guard is initialized in `day5_wk1/node.py` with a node-specific