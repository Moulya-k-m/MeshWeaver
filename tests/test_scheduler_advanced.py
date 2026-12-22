"""Tests for capability-aware, capacity-aware, explainable scheduling."""
import pytest

from meshweaver.scheduler import Scheduler


def test_capacity_saturation_excludes_full_worker():
    scheduler = Scheduler()
    scheduler.update_peer_load("busy", 10, 10, active_tasks=4, max_concurrent_tasks=4)
    scheduler.update_peer_load("ready", 35, 35, active_tasks=1, max_concurrent_tasks=4)

    assert scheduler.select_peer() == "ready"
    explanation = scheduler.explain_selection()
    assert explanation["selected"] == "ready"
    assert any(item["node_id"] == "busy" and "at_capacity" in item["reason"] for item in explanation["excluded"])


def test_capability_filtering_selects_matching_worker():
    scheduler = Scheduler()
    scheduler.update_peer_load("cpu-node", 5, 10, capabilities=["math"])
    scheduler.update_peer_load("gpu-node", 30, 30, capabilities=["math", "gpu"])

    assert scheduler.select_peer(required_capabilities=["gpu"]) == "gpu-node"
    with pytest.raises(RuntimeError, match="No available peers"):
        scheduler.select_peer(required_capabilities=["fpga"])


def test_weighted_scheduling_considers_latency_and_load():
    scheduler = Scheduler()
    scheduler.update_peer_load(
        "slow-far", 15, 20, active_tasks=3, max_concurrent_tasks=4, latency_ms=250.0
    )
    scheduler.update_peer_load(
        "fast-near", 18, 20, active_tasks=0, max_concurrent_tasks=4, latency_ms=2.0
    )
    assert scheduler.select_peer(strategy="weighted") == "fast-near"
