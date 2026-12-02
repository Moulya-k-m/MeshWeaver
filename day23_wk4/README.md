
# Day 23 – Intelligent Multi-Node Load Distribution

## Overview

Day 23 improves MeshWeaver's distributed scheduling system by
incorporating current node workload into scheduling decisions.

Previously, nodes were ranked using historical reliability,
CPU availability, RAM availability, and execution performance.

This milestone extends the existing scheduler with a workload
penalty to reduce repeated task allocation to heavily loaded nodes.

## Objectives

- Introduce load-aware node ranking.
- Consider active task counts during scheduling.
- Reduce preference for overloaded nodes.
- Preserve reliability-aware scheduling.
- Exclude dead nodes and stale resource reports.
- Integrate load-aware scheduling with the existing coordinator.

## Implementation

### LoadAwareReliabilityScheduler

File: load_aware_scheduler.py

Extends the existing ReliabilityAwareScheduler.

Features:
- Calculates the original reliability score.
- Applies a penalty based on active task count.
- Caps the maximum workload penalty.
- Maintains node eligibility validation.
- Provides an explanation for each scheduling decision.

### Scheduler Integration

The existing SchedulerIntegration now uses
LoadAwareReliabilityScheduler.

The coordinator and task dispatcher continue using
their existing interfaces.

## Scheduling Formula

Final Score = Base Reliability Score - Load Penalty

Load Penalty = min(
    Active Tasks × 2,
    30
)

The original reliability score continues considering:
- Historical reliability: 50%
- CPU availability: 25%
- RAM availability: 15%
- Execution performance: 10%

## Testing

Run:

python -m pytest day23_wk4 -v

Tests cover:
- Preference for less-loaded nodes.
- Workload penalty calculation.
- Maximum penalty enforcement.
- Reliability-based selection.
- Dead-node exclusion.
- Stale-report exclusion.
- Invalid task-count rejection.
- Invalid configuration rejection.
- Scheduling explanation.

## Key Outcome

MeshWeaver now considers both historical node
reliability and current workload when selecting
execution nodes.

This improves multi-node scheduling decisions
without replacing the existing distributed
execution architecture.

## Conclusion

Day 23 introduces load-aware scheduling into
MeshWeaver, improving workload distribution
while preserving existing reliability and
fault-tolerance mechanisms.
