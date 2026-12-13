import pytest
from meshweaver.scheduler import Scheduler


def test_stale_peer_metrics_are_not_scheduled():
    scheduler = Scheduler(metric_ttl=1)
    scheduler.update_peer_load("old", 1, 1, timestamp=1)
    with pytest.raises(RuntimeError, match="No available peers"):
        scheduler.select_peer()


def test_task_resource_constraints():
    scheduler = Scheduler()
    scheduler.update_peer_load("busy", 90, 90)
    scheduler.update_peer_load("free", 20, 30)
    assert scheduler.select_peer(max_cpu_percent=50) == "free"
