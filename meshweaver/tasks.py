"""Task lifecycle primitives, retry policies, and execution metrics."""
from __future__ import annotations

import asyncio
import statistics
import time
import uuid
from dataclasses import asdict, dataclass, field
from enum import IntEnum
from typing import Any


class TaskPriority(IntEnum):
    LOW = 1
    NORMAL = 2
    HIGH = 3
    CRITICAL = 4


@dataclass(frozen=True)
class RetryPolicy:
    """Configurable policy controlling task retries on transient peer failures."""

    max_retries: int = 3
    backoff_base: float = 0.05
    backoff_max: float = 1.0
    retry_on_timeout: bool = False

    def __post_init__(self):
        if isinstance(self.max_retries, bool) or not isinstance(self.max_retries, int) or self.max_retries < 1:
            raise ValueError("max_retries must be a positive integer")
        if self.backoff_base < 0 or self.backoff_max < 0:
            raise ValueError("backoff values must be non-negative")

    def delay_for_attempt(self, attempt: int) -> float:
        if attempt <= 0 or self.backoff_base == 0:
            return 0.0
        return min(self.backoff_max, self.backoff_base * (2 ** (attempt - 1)))


@dataclass
class TaskRecord:
    task_id: str
    operation: str
    status: str = "pending"
    submitted_at: float = field(default_factory=time.time)
    started_at: float | None = None
    finished_at: float | None = None
    result: Any = None
    error: str | None = None
    executor: str | None = None
    priority: int = TaskPriority.NORMAL
    attempts: int = 0
    max_retries: int = 3
    idempotency_key: str | None = None
    required_capabilities: list[str] = field(default_factory=list)
    execution_time_ms: float | None = None
    execution_mode: str | None = None
    diagnostics: dict[str, Any] | None = None

    def as_dict(self):
        return asdict(self)


class TaskManager:
    """In-memory task history with explicit lifecycle transitions and idempotency index."""

    TERMINAL = {"completed", "failed", "cancelled", "timed_out"}
    ALLOWED = {
        "pending": {"scheduled", "running", "failed", "cancelled"},
        "scheduled": {"running", "failed", "cancelled"},
        "running": {"completed", "failed", "cancelled", "timed_out"},
    }

    def __init__(self, history_limit: int = 1000):
        if history_limit < 1:
            raise ValueError("history_limit must be positive")
        self.history_limit = history_limit
        self.tasks: dict[str, TaskRecord] = {}
        self._idempotency_index: dict[str, str] = {}
        self._lock = asyncio.Lock()

    async def create(
        self,
        operation: str,
        task_id: str | None = None,
        *,
        priority: int = TaskPriority.NORMAL,
        max_retries: int = 3,
        idempotency_key: str | None = None,
        required_capabilities: list[str] | None = None,
        executor: str | None = None,
        execution_mode: str | None = None,
    ) -> TaskRecord:
        if not isinstance(operation, str) or not operation.strip():
            raise ValueError("operation must be a non-empty string")
        if isinstance(priority, bool) or not isinstance(priority, int) or not (1 <= priority <= 4):
            raise ValueError("priority must be an integer between 1 and 4")
        record = TaskRecord(
            task_id=task_id or uuid.uuid4().hex,
            operation=operation,
            priority=int(priority),
            max_retries=max_retries,
            idempotency_key=idempotency_key,
            required_capabilities=list(required_capabilities or []),
            executor=executor,
            execution_mode=execution_mode,
        )
        async with self._lock:
            if record.task_id in self.tasks:
                raise ValueError(f"Task already exists: {record.task_id}")
            if idempotency_key is not None and idempotency_key in self._idempotency_index:
                existing_id = self._idempotency_index[idempotency_key]
                if existing_id in self.tasks:
                    raise ValueError(f"Duplicate idempotency_key: {idempotency_key}")
            self.tasks[record.task_id] = record
            if idempotency_key is not None:
                self._idempotency_index[idempotency_key] = record.task_id
            while len(self.tasks) > self.history_limit:
                oldest = next(iter(self.tasks))
                if self.tasks[oldest].status not in self.TERMINAL:
                    break
                evicted = self.tasks.pop(oldest)
                if evicted.idempotency_key is not None:
                    self._idempotency_index.pop(evicted.idempotency_key, None)
        return record

    async def transition(self, task_id: str, status: str, **fields) -> TaskRecord:
        async with self._lock:
            record = self.tasks.get(task_id)
            if record is None:
                raise KeyError(task_id)
            if status not in self.ALLOWED.get(record.status, set()):
                raise ValueError(f"Invalid task transition: {record.status} -> {status}")
            record.status = status
            now = time.time()
            if status == "running" and record.started_at is None:
                record.started_at = now
            if status in self.TERMINAL:
                record.finished_at = now
                if record.started_at is not None and "execution_time_ms" not in fields:
                    record.execution_time_ms = round((now - record.started_at) * 1000.0, 3)
            for key, value in fields.items():
                if not hasattr(record, key) or key in {"task_id", "status"}:
                    raise ValueError(f"Invalid task field: {key}")
                setattr(record, key, value)
            return record

    def get_by_idempotency_key(self, idempotency_key: str) -> TaskRecord | None:
        task_id = self._idempotency_index.get(idempotency_key)
        if task_id is None:
            return None
        return self.tasks.get(task_id)

    def get(self, task_id: str):
        record = self.tasks.get(task_id)
        return record.as_dict() if record else None

    def list(self, status: str | None = None, limit: int | None = None):
        items = [
            record.as_dict()
            for record in reversed(list(self.tasks.values()))
            if status is None or record.status == status
        ]
        if limit is not None and limit >= 0:
            items = items[:limit]
        return items

    def get_metrics(self) -> dict[str, Any]:
        records = list(self.tasks.values())
        total = len(records)
        counts = {
            "pending": 0,
            "scheduled": 0,
            "running": 0,
            "completed": 0,
            "failed": 0,
            "cancelled": 0,
            "timed_out": 0,
        }
        latencies = []
        by_executor: dict[str, int] = {}
        by_operation: dict[str, int] = {}

        for record in records:
            counts[record.status] = counts.get(record.status, 0) + 1
            if record.execution_time_ms is not None:
                latencies.append(record.execution_time_ms)
            if record.executor:
                by_executor[record.executor] = by_executor.get(record.executor, 0) + 1
            by_operation[record.operation] = by_operation.get(record.operation, 0) + 1

        active = counts["pending"] + counts["scheduled"] + counts["running"]
        terminal_finished = counts["completed"] + counts["failed"] + counts["timed_out"]
        success_rate = round((counts["completed"] / terminal_finished) * 100.0, 2) if terminal_finished else 0.0

        avg_ms = round(statistics.mean(latencies), 3) if latencies else 0.0
        p50_ms = round(statistics.median(latencies), 3) if latencies else 0.0
        if latencies:
            sorted_lat = sorted(latencies)
            p95_idx = min(len(sorted_lat) - 1, round(0.95 * (len(sorted_lat) - 1)))
            p95_ms = round(sorted_lat[p95_idx], 3)
        else:
            p95_ms = 0.0

        return {
            "total": total,
            "active": active,
            "counts": counts,
            "success_rate": success_rate,
            "avg_latency_ms": avg_ms,
            "p50_latency_ms": p50_ms,
            "p95_latency_ms": p95_ms,
            "by_executor": by_executor,
            "by_operation": by_operation,
        }
