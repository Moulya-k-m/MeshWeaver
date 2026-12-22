"""Optional FastAPI control plane for a running MeshWeaver node.

This API is unauthenticated by default for local demonstrations only.
Set MESHWEAVER_API_KEY (or pass api_key) to enforce X-API-Key authentication,
and keep it bound to 127.0.0.1 unless placed behind a TLS reverse proxy.
"""
import hmac
import inspect
import os


def create_app(node, *, api_key=None):
    try:
        from fastapi import Depends, FastAPI, Header, HTTPException
        from pydantic import BaseModel, Field
    except ImportError as exc:  # pragma: no cover - depends on optional extra
        raise RuntimeError(
            "Install MeshWeaver dashboard extras: pip install 'meshweaver[dashboard]'"
        ) from exc

    configured_key = api_key if api_key is not None else os.getenv("MESHWEAVER_API_KEY")

    def verify_api_key(x_api_key: str | None = Header(default=None)):
        if not configured_key:
            return
        if not x_api_key or not hmac.compare_digest(x_api_key, configured_key):
            raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key")

    app = FastAPI(
        title="MeshWeaver Control API",
        version="0.2.0",
        dependencies=[Depends(verify_api_key)],
    )

    class TaskRequest(BaseModel):
        operation: str = Field(min_length=1, max_length=128)
        args: list = Field(default_factory=list)
        timeout: float = Field(default=30, gt=0, le=3600)
        retries: int = Field(default=3, ge=1, le=20)
        priority: int = Field(default=2, ge=1, le=4)
        idempotency_key: str | None = Field(default=None, max_length=128)
        required_capabilities: list[str] = Field(default_factory=list)
        max_cpu_percent: float = Field(default=100, ge=0, le=100)
        max_memory_percent: float = Field(default=100, ge=0, le=100)
        strategy: str = Field(default="least_cpu", pattern="^(least_cpu|weighted)$")

    class JoinPeerRequest(BaseModel):
        host: str = Field(min_length=1, max_length=255)
        port: int = Field(ge=1, le=65535)
        node_id: str = Field(min_length=1, max_length=128)

    @app.get("/health")
    async def health():
        return {"status": "ok", "node_id": node.get_node_id()}

    @app.get("/status")
    async def status():
        return node.get_status()

    @app.get("/peers")
    async def peers():
        if hasattr(node, "get_peers_detailed"):
            return node.get_peers_detailed()
        return [
            {"node_id": p.node_id, "host": p.host, "port": p.port}
            for p in node.get_peers()
        ]

    @app.post("/peers")
    async def join_peer(request: JoinPeerRequest):
        if not hasattr(node, "join_network"):
            raise HTTPException(status_code=501, detail="Node does not support join_network")
        try:
            joined = await node.join_network(request.host, request.port, request.node_id)
            return {"status": "joined" if joined else "failed", "peer": request.model_dump()}
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/tasks")
    async def tasks(status: str | None = None, limit: int | None = None):
        sig = inspect.signature(node.list_tasks)
        if "status" in sig.parameters:
            return node.list_tasks(status=status, limit=limit)
        items = node.list_tasks()
        if status is not None:
            items = [t for t in items if t.get("status") == status]
        if limit is not None and limit >= 0:
            items = items[:limit]
        return items

    @app.get("/tasks/{task_id}")
    async def task(task_id: str):
        item = node.get_task(task_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Task not found")
        return item

    @app.post("/tasks/{task_id}/cancel")
    async def cancel_task(task_id: str):
        if not hasattr(node, "cancel_task"):
            raise HTTPException(status_code=501, detail="Cancellation not supported")
        cancelled = await node.cancel_task(task_id)
        if not cancelled:
            raise HTTPException(status_code=404, detail="Active task not found")
        return {"status": "cancelled", "task_id": task_id}

    @app.post("/tasks")
    async def submit(request: TaskRequest):
        try:
            sig = inspect.signature(node.submit_task)
            kwargs = {}
            if "retries" in sig.parameters:
                kwargs["retries"] = request.retries
            if "priority" in sig.parameters:
                kwargs["priority"] = request.priority
            if "idempotency_key" in sig.parameters and request.idempotency_key is not None:
                kwargs["idempotency_key"] = request.idempotency_key
            if "required_capabilities" in sig.parameters and request.required_capabilities:
                kwargs["required_capabilities"] = request.required_capabilities
            if "max_cpu_percent" in sig.parameters:
                kwargs["max_cpu_percent"] = request.max_cpu_percent
            if "max_memory_percent" in sig.parameters:
                kwargs["max_memory_percent"] = request.max_memory_percent
            if "strategy" in sig.parameters:
                kwargs["strategy"] = request.strategy

            result = await node.submit_task(
                request.operation,
                request.args,
                request.timeout,
                **kwargs,
            )
            latest = node.list_tasks()[:1]
            execution_mode = (
                "local"
                if latest and latest[0].get("executor") == node.get_node_id()
                else "remote_or_peer"
            )
            return {
                "status": "completed",
                "result": result,
                "execution_mode": execution_mode,
                "task": latest[0] if latest else None,
                "tasks": latest,
            }
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/metrics")
    async def metrics():
        task_metrics = node.get_task_metrics() if hasattr(node, "get_task_metrics") else {}
        node_status = node.get_status()
        peers_list = node.get_peers_detailed() if hasattr(node, "get_peers_detailed") else []
        online = sum(1 for p in peers_list if p.get("status") != "offline")
        offline = len(peers_list) - online
        return {
            "node_id": node.get_node_id(),
            "resources": node_status.get("resources", {}),
            "peers": {
                "total": len(peers_list),
                "online": online,
                "offline": offline,
            },
            "tasks": task_metrics,
        }

    @app.get("/topology")
    async def topology():
        if hasattr(node, "get_topology"):
            return node.get_topology()
        return {"nodes": [], "edges": []}

    @app.get("/dht")
    async def dht_stats():
        if hasattr(node, "dht") and hasattr(node.dht, "get_stats"):
            return node.dht.get_stats()
        return {}

    @app.get("/scheduler/explain")
    async def explain_scheduler(
        max_cpu_percent: float = 100,
        max_memory_percent: float = 100,
        strategy: str = "least_cpu",
    ):
        if hasattr(node, "scheduler") and hasattr(node.scheduler, "explain_selection"):
            return node.scheduler.explain_selection(
                max_cpu_percent=max_cpu_percent,
                max_memory_percent=max_memory_percent,
                strategy=strategy,
            )
        return {"selected": None, "eligible": [], "excluded": []}

    return app
