
import json
import pytest

from day16_wk3.execution_tracker import ExecutionTracker
from day20_wk4.task_dispatcher import TaskDispatcher


class FakeScheduler:
    def __init__(self, selected_node):
        self.selected_node = selected_node

    def select_node(self):
        return self.selected_node


def sample_node():
    return {
        "node_id": "node-8002",
        "host": "127.0.0.1",
        "tcp_port": 8002,
        "score": 92.5,
    }


def create_tracker(tmp_path):
    return ExecutionTracker(tmp_path / "execution_history.jsonl")


def test_remote_success_is_tracked(tmp_path):
    tracker = create_tracker(tmp_path)

    dispatcher = TaskDispatcher(
        FakeScheduler(sample_node()),
        remote_executor=lambda **kwargs: 30,
        execution_tracker=tracker,
    )

    result = dispatcher.dispatch("add", 10, 20)

    tasks = tracker.get_all_tasks()
    assert len(tasks) == 1

    task_id = next(iter(tasks))
    event = tracker.get_task(task_id)

    assert result == 30
    assert event["status"] == "COMPLETED"
    assert event["node"] == "node-8002"
    assert event["execution_mode"] == "REMOTE"
    assert event["duration_seconds"] >= 0


def test_remote_failure_is_tracked(tmp_path):
    tracker = create_tracker(tmp_path)

    def failing_remote(**kwargs):
        raise ConnectionError("Remote connection failed")

    dispatcher = TaskDispatcher(
        FakeScheduler(sample_node()),
        remote_executor=failing_remote,
        execution_tracker=tracker,
    )

    with pytest.raises(ConnectionError):
        dispatcher.dispatch("add", 10, 20)

    event = next(iter(tracker.get_all_tasks().values()))

    assert event["status"] == "FAILED"
    assert event["node"] == "node-8002"
    assert event["execution_mode"] == "REMOTE"
    assert "Remote connection failed" in event["error"]


def test_local_success_is_tracked(tmp_path):
    tracker = create_tracker(tmp_path)

    dispatcher = TaskDispatcher(
        FakeScheduler(None),
        remote_executor=lambda **kwargs: None,
        local_executor=lambda task, *args, **kwargs: sum(args),
        execution_tracker=tracker,
    )

    result = dispatcher.dispatch("add", 10, 20)

    event = next(iter(tracker.get_all_tasks().values()))

    assert result == 30
    assert event["status"] == "COMPLETED"
    assert event["node"] == "LOCAL"
    assert event["execution_mode"] == "LOCAL"


def test_local_failure_is_tracked(tmp_path):
    tracker = create_tracker(tmp_path)

    def failing_local(task, *args, **kwargs):
        raise ValueError("Local execution failed")

    dispatcher = TaskDispatcher(
        FakeScheduler(None),
        remote_executor=lambda **kwargs: None,
        local_executor=failing_local,
        execution_tracker=tracker,
    )

    with pytest.raises(ValueError):
        dispatcher.dispatch("add", 10, 20)

    event = next(iter(tracker.get_all_tasks().values()))

    assert event["status"] == "FAILED"
    assert event["node"] == "LOCAL"
    assert event["execution_mode"] == "LOCAL"
    assert "Local execution failed" in event["error"]


def test_missing_local_executor_is_tracked(tmp_path):
    tracker = create_tracker(tmp_path)

    dispatcher = TaskDispatcher(
        FakeScheduler(None),
        remote_executor=lambda **kwargs: None,
        execution_tracker=tracker,
    )

    with pytest.raises(RuntimeError):
        dispatcher.dispatch("add", 10, 20)

    event = next(iter(tracker.get_all_tasks().values()))

    assert event["status"] == "FAILED"
    assert event["execution_mode"] == "LOCAL"


def test_execution_history_survives_restart(tmp_path):
    log_file = tmp_path / "execution_history.jsonl"

    tracker1 = ExecutionTracker(log_file)

    dispatcher = TaskDispatcher(
        FakeScheduler(sample_node()),
        remote_executor=lambda **kwargs: 100,
        execution_tracker=tracker1,
    )

    dispatcher.dispatch("multiply", 10, 10)

    task_id = next(iter(tracker1.get_all_tasks()))

    tracker2 = ExecutionTracker(log_file)
    restored = tracker2.load_history()

    assert restored == 3
    assert tracker2.get_status(task_id) == "COMPLETED"
    assert tracker2.get_task(task_id)["execution_mode"] == "REMOTE"

    with log_file.open("r", encoding="utf-8") as file:
        events = [json.loads(line) for line in file]

    assert [event["status"] for event in events] == [
        "SUBMITTED",
        "ASSIGNED",
        "COMPLETED",
    ]
