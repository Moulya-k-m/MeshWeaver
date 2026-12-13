"""Optional FastAPI control plane for a running MeshWeaver node.

This API is intentionally unauthenticated for local demonstrations only.
Bind it to 127.0.0.1 unless you add an authentication/TLS gateway.
"""

def create_app(node):
    try:
        from fastapi import FastAPI, HTTPException
        from pydantic import BaseModel, Field
    except ImportError as exc:  # pragma: no cover - depends on optional extra
        raise RuntimeError("Install MeshWeaver dashboard extras: pip install 'meshweaver[dashboard]'") from exc

    app = FastAPI(title="MeshWeaver Control API", version="0.2.0")

    class TaskRequest(BaseModel):
        operation: str = Field(min_length=1, max_length=128)
        args: list = Field(default_factory=list)
        timeout: float = Field(default=30, gt=0, le=3600)

    @app.get("/health")
    async def health():
        return {"status": "ok", "node_id": node.get_node_id()}

    @app.get("/status")
    async def status():
        return node.get_status()

    @app.get("/peers")
    async def peers():
        return [{"node_id": p.node_id, "host": p.host, "port": p.port}
                for p in node.get_peers()]

    @app.get("/tasks")
    async def tasks():
        return node.list_tasks()

    @app.get("/tasks/{task_id}")
    async def task(task_id: str):
        item = node.get_task(task_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Task not found")
        return item

    @app.post("/tasks")
    async def submit(request: TaskRequest):
        try:
            result = await node.submit_task(request.operation, request.args, request.timeout)
            latest = node.list_tasks()[:1]
            execution_mode = (
                "local" if latest and latest[0].get("executor") == node.get_node_id()
                else "remote_or_peer"
            )
            return {
                "status": "completed",
                "result": result,
                "execution_mode": execution_mode,
                "tasks": latest,
            }
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return app
