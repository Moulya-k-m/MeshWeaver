"""Tests for extended Control API endpoints and Dashboard visualization helpers."""
from fastapi.testclient import TestClient

from meshweaver import MeshNode, Peer
from meshweaver.api import create_app
from meshweaver.dashboard import build_topology_svg


def test_extended_control_api_endpoints():
    node = MeshNode(node_id="api-master", capabilities=["math", "stats"])
    node.add_peer(Peer("worker-alpha", "127.0.0.1", 19001))
    node.scheduler.update_peer_load(
        "worker-alpha",
        22.5,
        40.0,
        active_tasks=1,
        max_concurrent_tasks=4,
        capabilities=["math"],
        latency_ms=4.2,
    )

    client = TestClient(create_app(node))

    assert client.get("/health").json()["status"] == "ok"

    peers = client.get("/peers").json()
    assert len(peers) == 1
    assert peers[0]["node_id"] == "worker-alpha"
    assert peers[0]["capabilities"] == ["math"]

    explain = client.get("/scheduler/explain").json()
    assert explain["selected"] == "worker-alpha"

    topo = client.get("/topology").json()
    assert len(topo["nodes"]) == 2
    assert len(topo["edges"]) == 1

    dht = client.get("/dht").json()
    assert "bucket_count" in dht

    metrics = client.get("/metrics").json()
    assert metrics["peers"]["total"] == 1


def test_api_task_submit_and_local_fallback_metrics():
    node = MeshNode(node_id="api-solo")
    client = TestClient(create_app(node))

    res = client.post(
        "/tasks",
        json={"operation": "multiply", "args": [6, 7], "priority": 3, "strategy": "weighted"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["result"] == 42
    assert body["execution_mode"] == "local"
    task_id = body["task"]["task_id"]

    fetched = client.get(f"/tasks/{task_id}")
    assert fetched.status_code == 200
    assert fetched.json()["priority"] == 3

    metrics = client.get("/metrics").json()
    assert metrics["tasks"]["counts"]["completed"] == 1
    assert metrics["tasks"]["success_rate"] == 100.0


def test_topology_svg_rendering():
    svg = build_topology_svg(
        {
            "nodes": [
                {"node_id": "coord", "role": "local", "status": "online", "cpu_percent": 12.0},
                {"node_id": "worker-1", "role": "peer", "status": "online", "cpu_percent": 25.0},
                {"node_id": "worker-2", "role": "peer", "status": "offline", "cpu_percent": 0.0},
            ],
            "edges": [
                {"source": "coord", "target": "worker-1", "status": "online", "latency_ms": 1.8},
                {"source": "coord", "target": "worker-2", "status": "offline", "latency_ms": None},
            ],
        }
    )
    assert svg.startswith("<svg")
    assert "coord" in svg
    assert "worker-1" in svg
    assert "1.8 ms" in svg
