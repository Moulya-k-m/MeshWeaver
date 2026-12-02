
import pytest

from day23_wk4.load_aware_scheduler import (
    LoadAwareReliabilityScheduler,
)


@pytest.fixture
def scheduler():
    reliability = {
        "NODE_A": {
            "completed": 95,
            "failed": 5,
            "total": 100,
            "success_rate": 95.0,
        },
        "NODE_B": {
            "completed": 95,
            "failed": 5,
            "total": 100,
            "success_rate": 95.0,
        },
        "NODE_C": {
            "completed": 95,
            "failed": 5,
            "total": 100,
            "success_rate": 95.0,
        },
    }

    execution_times = {
        "NODE_A": 1.0,
        "NODE_B": 1.0,
        "NODE_C": 1.0,
    }

    return LoadAwareReliabilityScheduler(
        reliability_stats=reliability,
        execution_times=execution_times,
    )


def make_node(node_id, active_tasks):
    return {
        "node_id": node_id,
        "cpu": 30,
        "ram": 40,
        "active_tasks": active_tasks,
        "alive": True,
        "report_fresh": True,
    }


def test_less_loaded_node_gets_preferred(scheduler):
    nodes = [
        make_node("NODE_A", 8),
        make_node("NODE_B", 1),
        make_node("NODE_C", 4),
    ]

    selected = scheduler.select_node(nodes)

    assert selected["node_id"] == "NODE_B"


def test_load_penalty_reduces_node_score(scheduler):
    light = scheduler._score_node(make_node("NODE_A", 1))
    heavy = scheduler._score_node(make_node("NODE_B", 5))

    assert heavy["score"] < light["score"]
    assert heavy["base_score"] == light["base_score"]


def test_load_penalty_is_capped(scheduler):
    result = scheduler._score_node(
        make_node("NODE_A", 100)
    )

    assert result["load_penalty"] == 30.0


def test_reliability_still_affects_selection():
    scheduler = LoadAwareReliabilityScheduler(
        reliability_stats={
            "RELIABLE": {
                "completed": 100,
                "failed": 0,
                "total": 100,
                "success_rate": 100.0,
            },
            "UNRELIABLE": {
                "completed": 60,
                "failed": 40,
                "total": 100,
                "success_rate": 60.0,
            },
        },
        execution_times={
            "RELIABLE": 1.0,
            "UNRELIABLE": 1.0,
        },
    )

    nodes = [
        make_node("RELIABLE", 2),
        make_node("UNRELIABLE", 0),
    ]

    selected = scheduler.select_node(nodes)

    assert selected["node_id"] == "RELIABLE"


def test_dead_nodes_are_excluded(scheduler):
    nodes = [
        make_node("NODE_A", 0),
        {
            **make_node("NODE_B", 0),
            "alive": False,
        },
    ]

    ranked = scheduler.rank_nodes(nodes)

    assert len(ranked) == 1
    assert ranked[0]["node_id"] == "NODE_A"


def test_stale_nodes_are_excluded(scheduler):
    nodes = [
        make_node("NODE_A", 0),
        {
            **make_node("NODE_B", 0),
            "report_fresh": False,
        },
    ]

    ranked = scheduler.rank_nodes(nodes)

    assert len(ranked) == 1
    assert ranked[0]["node_id"] == "NODE_A"


def test_invalid_active_task_count_is_rejected(scheduler):
    node = make_node("NODE_A", True)

    assert scheduler._score_node(node) is None


def test_invalid_penalty_configuration():
    with pytest.raises(ValueError):
        LoadAwareReliabilityScheduler(
            {}, {},
            load_penalty_per_task=-1,
        )

    with pytest.raises(ValueError):
        LoadAwareReliabilityScheduler(
            {}, {},
            max_load_penalty=-1,
        )


def test_selection_explains_load_penalty(scheduler):
    result = scheduler.select_node([
        make_node("NODE_A", 3),
        make_node("NODE_B", 1),
    ])

    assert "load penalty" in result["reason"]
    assert "load_penalty" in result
    assert "base_score" in result
