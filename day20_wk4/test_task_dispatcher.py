
import pytest

from day20_wk4.task_dispatcher import TaskDispatcher


class FakeScheduler:
    def __init__(self, selected_node):
        self.selected_node = selected_node
        self.calls = 0

    def select_node(self):
        self.calls += 1
        return self.selected_node


def sample_node():
    return {
        "node_id": "node-8002",
        "host": "127.0.0.1",
        "tcp_port": 8002,
        "score": 92.5,
    }


def test_dispatch_uses_selected_remote_node():
    scheduler = FakeScheduler(sample_node())
    received = {}

    def remote_executor(**kwargs):
        received.update(kwargs)
        return "remote-result"

    dispatcher = TaskDispatcher(scheduler, remote_executor)

    result = dispatcher.dispatch("add", 10, 20, mode="fast")

    assert result == "remote-result"
    assert received["host"] == "127.0.0.1"
    assert received["tcp_port"] == 8002
    assert received["task"] == "add"
    assert received["args"] == (10, 20)
    assert received["kwargs"] == {"mode": "fast"}


def test_dispatch_uses_local_fallback_when_no_node():
    scheduler = FakeScheduler(None)
    calls = []

    def local_executor(task, *args, **kwargs):
        calls.append((task, args, kwargs))
        return 30

    dispatcher = TaskDispatcher(
        scheduler,
        remote_executor=lambda **kwargs: None,
        local_executor=local_executor,
    )

    result = dispatcher.dispatch("add", 10, 20)

    assert result == 30
    assert calls == [("add", (10, 20), {})]


def test_no_node_and_no_local_executor_raises_error():
    dispatcher = TaskDispatcher(
        FakeScheduler(None),
        remote_executor=lambda **kwargs: None,
    )

    with pytest.raises(RuntimeError, match="No suitable remote node"):
        dispatcher.dispatch("add", 10, 20)


def test_remote_failure_does_not_trigger_local_retry():
    local_calls = []

    def failing_remote(**kwargs):
        raise ConnectionError("Remote connection failed")

    def local_executor(task, *args, **kwargs):
        local_calls.append(task)

    dispatcher = TaskDispatcher(
        FakeScheduler(sample_node()),
        remote_executor=failing_remote,
        local_executor=local_executor,
    )

    with pytest.raises(ConnectionError):
        dispatcher.dispatch("add", 10, 20)

    assert local_calls == []


def test_scheduler_is_called_once_per_dispatch():
    scheduler = FakeScheduler(sample_node())

    dispatcher = TaskDispatcher(
        scheduler,
        remote_executor=lambda **kwargs: "success",
    )

    dispatcher.dispatch("add", 1, 2)

    assert scheduler.calls == 1
