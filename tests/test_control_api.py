from fastapi.testclient import TestClient

from meshweaver.api import create_app


class DummyNode:
    def get_node_id(self):
        return "test-node"

    def get_status(self):
        return {
            "node_id": "test-node",
            "peer_count": 0,
            "resources": {"cpu_percent": 10.0, "memory_percent": 20.0},
        }

    def get_peers(self):
        return []

    def list_tasks(self):
        return []

    def get_task(self, task_id):
        return None

    async def submit_task(self, operation, args, timeout):
        assert operation == "add"
        assert args == [10, 20]
        assert timeout == 30
        return sum(args)


def test_submit_task_accepts_json_body():
    client = TestClient(create_app(DummyNode()))
    response = client.post("/tasks", json={"operation": "add", "args": [10, 20]})
    assert response.status_code == 200
    assert response.json()["result"] == 30


def test_real_node_executes_builtin_task_locally_without_peers():
    import asyncio
    from meshweaver import MeshNode

    async def run():
        node = MeshNode(node_id="standalone-test-node")
        result = await node.submit_task("add", [10, 20])
        assert result == 30
        task = node.list_tasks()[0]
        assert task["status"] == "completed"
        assert task["executor"] == "standalone-test-node"

    asyncio.run(run())


def test_control_api_uses_local_fallback_when_no_peers_exist():
    import asyncio
    from meshweaver import MeshNode

    node = MeshNode(node_id="api-standalone-node")
    client = TestClient(create_app(node))
    response = client.post("/tasks", json={"operation": "add", "args": [10, 20]})
    assert response.status_code == 200
    body = response.json()
    assert body["result"] == 30
    assert body["execution_mode"] == "local"
    assert body["tasks"][0]["executor"] == "api-standalone-node"
