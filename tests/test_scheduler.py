
import pytest

from meshweaver.scheduler import Scheduler


def test_selects_lowest_cpu_peer():
    scheduler = Scheduler()

    scheduler.update_peer_load("node-A", 75, 40)
    scheduler.update_peer_load("node-B", 22, 60)
    scheduler.update_peer_load("node-C", 48, 30)

    assert scheduler.select_peer() == "node-B"


def test_memory_breaks_cpu_tie():
    scheduler = Scheduler()

    scheduler.update_peer_load("node-A", 30, 80)
    scheduler.update_peer_load("node-B", 30, 20)

    assert scheduler.select_peer() == "node-B"


def test_node_id_breaks_complete_tie():
    scheduler = Scheduler()

    scheduler.update_peer_load("node-B", 30, 20)
    scheduler.update_peer_load("node-A", 30, 20)

    assert scheduler.select_peer() == "node-A"


def test_unavailable_peer_is_not_selected():
    scheduler = Scheduler()

    scheduler.update_peer_load("node-A", 10, 10)
    scheduler.update_peer_load("node-B", 50, 50)

    scheduler.set_peer_availability("node-A", False)

    assert scheduler.select_peer() == "node-B"


def test_no_available_peers():
    scheduler = Scheduler()

    scheduler.update_peer_load("node-A", 20, 30)
    scheduler.set_peer_availability("node-A", False)

    with pytest.raises(RuntimeError):
        scheduler.select_peer()


def test_invalid_cpu_usage():
    scheduler = Scheduler()

    with pytest.raises(ValueError):
        scheduler.update_peer_load("node-A", 120, 40)


def test_invalid_memory_usage():
    scheduler = Scheduler()

    with pytest.raises(ValueError):
        scheduler.update_peer_load("node-A", 30, -10)


def test_invalid_node_id():
    scheduler = Scheduler()

    with pytest.raises(ValueError):
        scheduler.update_peer_load("", 30, 40)


def test_remove_peer():
    scheduler = Scheduler()

    scheduler.update_peer_load("node-A", 30, 40)

    assert scheduler.remove_peer("node-A") is True
    assert scheduler.remove_peer("node-A") is False
