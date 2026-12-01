### Day 22 – Bounded Failed-Node Task Recovery

**Objective:** Improve fault tolerance by recovering tasks assigned to failed nodes while preventing unlimited retries.

**Implemented Features:**
- Added failed-node task recovery using the existing `TaskStore.requeue_from()` mechanism.
- Identifies tasks that remain in the `RUNNING` state on a failed node.
- Requeues eligible tasks so that another available node can claim and execute them.
- Increments the retry counter during each recovery attempt.
- Enforces the maximum retry limit to prevent endless task re-execution.
- Marks tasks as `FAILED` when the retry limit is exhausted.
- Preserves completed tasks and ignores tasks assigned to other nodes.

**Testing:**
- Added `day22_wk4/test_day22_recovery.py`.
- Verified failed-node recovery, reassignment, retry limits, and recovery exclusions.
- Day 22 tests: **5 passed**.
- Full project regression: **99 passed**.

**Status:** Completed

**Outcome:** MeshWeaver now supports bounded recovery of tasks left running on failed nodes, improving fault tolerance and preventing unlimited recovery attempts.