import time
from types import SimpleNamespace

import pytest

from day21_wk4.coordinator import MeshWeaverCoordinator


def make_node(with_peer=True):
    peers = {}
    reports = {}

    if with_peer:
        node_id = "node-8002"

        peers[node_id] = SimpleNamespace(
            node_id=node_id,
            host="127.0.0.1",
            tcp_port=8002,
            state="ALIVE",
        )

        reports[node_id] = {
            "received_at": time.monotonic(),
            "snapshot": {
                "cpu": 20.0,
                "ram": 30.0,
                "active_tasks": 1,
            },
        }

    return SimpleNamespace(
        table=SimpleNamespace(peers=peers),
        scheduler=SimpleNamespace(load_reports=reports),
    )


def test_coordinator_dispatches_and_tracks_remote_task(tmp_path):
    node = make_node()
    history = tmp_path / "execution_history.jsonl"
    received = {}

    def remote_executor(**kwargs):
        received.update(kwargs)
        return 30

    coordinator = MeshWeaverCoordinator(
        node=node,
        remote_executor=remote_executor,
        history_file=history,
    )

    result = coordinator.dispatch("add", 10, 20)

    assert result == 30
    assert received["host"] == "127.0.0.1"
    assert received["tcp_port"] == 8002

    tasks = coordinator.tracker.get_all_tasks()
    assert len(tasks) == 1

    task = next(iter(tasks.values()))
    assert task["status"] == "COMPLETED"
    assert task["node"] == "node-8002"
    assert task["execution_mode"] == "REMOTE"
    assert task["duration_seconds"] >= 0


def test_coordinator_uses_local_fallback(tmp_path):
    node = make_node(with_peer=False)
    history = tmp_path / "execution_history.jsonl"
    local_calls = []

    def local_executor(task, *args, **kwargs):
        local_calls.append((task, args, kwargs))
        return 42

    coordinator = MeshWeaverCoordinator(
        node=node,
        remote_executor=lambda **kwargs: None,
        local_executor=local_executor,
        history_file=history,
    )

    result = coordinator.dispatch("calculate", 6, 7)

    assert result == 42
    assert local_calls == [("calculate", (6, 7), {})]

    task = next(iter(coordinator.tracker.get_all_tasks().values()))
    assert task["status"] == "COMPLETED"
    assert task["node"] == "LOCAL"
    assert task["execution_mode"] == "LOCAL"


def test_coordinator_tracks_remote_failure_without_local_retry(tmp_path):
    node = make_node()
    history = tmp_path / "execution_history.jsonl"
    local_calls = []

    def failing_remote(**kwargs):
        raise ConnectionError("Remote execution failed")

    def local_executor(task, *args, **kwargs):
        local_calls.append(task)

    coordinator = MeshWeaverCoordinator(
        node=node,
        remote_executor=failing_remote,
        local_executor=local_executor,
        history_file=history,
    )

    with pytest.raises(ConnectionError):
        coordinator.dispatch("calculate", 5, 5)

    assert local_calls == []

    task = next(iter(coordinator.tracker.get_all_tasks().values()))
    assert task["status"] == "FAILED"
    assert task["node"] == "node-8002"
    assert task["execution_mode"] == "REMOTE"


def test_coordinator_refreshes_historical_statistics(tmp_path):
    node = make_node()
    history = tmp_path / "execution_history.jsonl"

    coordinator = MeshWeaverCoordinator(
        node=node,
        remote_executor=lambda **kwargs: "done",
        history_file=history,
    )

    coordinator.dispatch("first_task")

    coordinator.refresh_history()

    assert coordinator.reliability.events
    assert coordinator.scheduler.scheduler.reliability_stats[
        "node-8002"
    ]["completed"] == 1
