"""Professional Streamlit monitoring dashboard for a MeshWeaver node."""
import html
import math
import os
import time
import requests


def fetch_api(api_base: str, path: str, *, api_key: str | None = None, timeout: float = 3.0):
    headers = {"X-API-Key": api_key} if api_key else {}
    response = requests.get(api_base.rstrip("/") + path, headers=headers, timeout=timeout)
    response.raise_for_status()
    return response.json()


def post_api(api_base: str, path: str, payload: dict | None = None, *, api_key: str | None = None, timeout: float = 35.0):
    headers = {"X-API-Key": api_key} if api_key else {}
    return requests.post(
        api_base.rstrip("/") + path,
        json=payload or {},
        headers=headers,
        timeout=timeout,
    )


def build_topology_svg(topology: dict, width: int = 720, height: int = 340) -> str:
    """Render an inline SVG graph of the local node and connected peers."""
    nodes = topology.get("nodes", [])
    edges = topology.get("edges", [])
    if not nodes:
        return "<p style='color:#6b7280;'>No topology nodes reported.</p>"

    cx, cy = width / 2.0, height / 2.0
    radius = min(width, height) * 0.34
    positions: dict[str, tuple[float, float]] = {}

    local_nodes = [n for n in nodes if n.get("role") == "local"]
    peer_nodes = [n for n in nodes if n.get("role") != "local"]

    if local_nodes:
        positions[local_nodes[0]["node_id"]] = (cx, cy)
    for idx, node in enumerate(peer_nodes):
        angle = (2.0 * math.pi * idx) / max(1, len(peer_nodes)) - math.pi / 2.0
        positions[node["node_id"]] = (
            cx + radius * math.cos(angle),
            cy + radius * math.sin(angle),
        )

    status_color = {
        "online": "#10b981",
        "degraded": "#f59e0b",
        "offline": "#ef4444",
        "stopped": "#6b7280",
        "unknown": "#6b7280",
    }

    parts = [
        f"<svg viewBox='0 0 {width} {height}' width='100%' height='{height}' "
        "style='background:#0f172a;border-radius:10px;border:1px solid #1e293b;'>"
    ]

    for edge in edges:
        src = positions.get(edge.get("source"))
        dst = positions.get(edge.get("target"))
        if not src or not dst:
            continue
        color = status_color.get(edge.get("status", "unknown"), "#64748b")
        dash = " stroke-dasharray='5,5'" if edge.get("status") == "offline" else ""
        parts.append(
            f"<line x1='{src[0]:.1f}' y1='{src[1]:.1f}' x2='{dst[0]:.1f}' y2='{dst[1]:.1f}' "
            f"stroke='{color}' stroke-width='2.2' opacity='0.85'{dash}/>"
        )
        lat = edge.get("latency_ms")
        if lat is not None:
            mx, my = (src[0] + dst[0]) / 2.0, (src[1] + dst[1]) / 2.0
            parts.append(
                f"<text x='{mx:.1f}' y='{my - 6:.1f}' fill='#cbd5e1' font-size='11' "
                f"text-anchor='middle'>{lat:.1f} ms</text>"
            )

    for node in nodes:
        nid = node["node_id"]
        x, y = positions.get(nid, (cx, cy))
        is_local = node.get("role") == "local"
        r = 28 if is_local else 22
        fill = "#2563eb" if is_local else "#1e293b"
        stroke = status_color.get(node.get("status", "unknown"), "#94a3b8")
        label = html.escape(nid[:14])
        cpu = node.get("cpu_percent")
        cpu_txt = f"CPU {cpu:.0f}%" if isinstance(cpu, (int, float)) else node.get("status", "")
        parts.append(
            f"<circle cx='{x:.1f}' cy='{y:.1f}' r='{r}' fill='{fill}' "
            f"stroke='{stroke}' stroke-width='3'/>"
        )
        parts.append(
            f"<text x='{x:.1f}' y='{y + 4:.1f}' fill='#f8fafc' font-size='11' "
            f"font-weight='600' text-anchor='middle'>{label}</text>"
        )
        parts.append(
            f"<text x='{x:.1f}' y='{y + r + 15:.1f}' fill='#94a3b8' font-size='10' "
            f"text-anchor='middle'>{html.escape(str(cpu_txt))}</text>"
        )

    parts.append("</svg>")
    return "".join(parts)


def render_dashboard():
    import pandas as pd
    import streamlit as st

    st.set_page_config(page_title="MeshWeaver Monitor", page_icon="🕸️", layout="wide")
    st.title("🕸️ MeshWeaver — Distributed P2P Monitor")
    st.caption("Real-time telemetry from the MeshWeaver Control API (no simulated metrics)")

    st.sidebar.header("Connection")
    api = st.sidebar.text_input(
        "Control API URL",
        os.getenv("MESHWEAVER_API", "http://127.0.0.1:8000"),
    ).rstrip("/")
    api_key = st.sidebar.text_input(
        "API Key (optional)",
        value=os.getenv("MESHWEAVER_API_KEY", ""),
        type="password",
    ) or None

    auto_refresh = st.sidebar.checkbox("Auto-refresh", value=False)
    refresh_seconds = st.sidebar.slider("Refresh interval (s)", 2, 15, 3)
    if st.sidebar.button("Refresh now"):
        st.rerun()

    with st.sidebar.expander("Join a peer"):
        p_host = st.text_input("Peer Host", "127.0.0.1")
        p_port = st.number_input("Peer Port", min_value=1, max_value=65535, value=8889)
        p_id = st.text_input("Peer Node ID", "worker-1")
        if st.button("Connect Peer"):
            try:
                resp = post_api(
                    api,
                    "/peers",
                    {"host": p_host, "port": int(p_port), "node_id": p_id},
                    api_key=api_key,
                )
                if resp.ok:
                    st.sidebar.success(f"Joined {p_id}")
                    st.rerun()
                else:
                    st.sidebar.error(resp.text)
            except requests.RequestException as exc:
                st.sidebar.error(f"Join failed: {exc}")

    try:
        status = fetch_api(api, "/status", api_key=api_key)
        peers = fetch_api(api, "/peers", api_key=api_key)
        tasks = fetch_api(api, "/tasks", api_key=api_key)
        metrics = fetch_api(api, "/metrics", api_key=api_key)
        topology = fetch_api(api, "/topology", api_key=api_key)
        dht_stats = fetch_api(api, "/dht", api_key=api_key)
    except Exception as exc:
        st.error(f"Cannot reach {api}. Start a node and its Control API first. Details: {exc}")
        st.caption("Example: python -m meshweaver.api_server --host 127.0.0.1 --port 8888 --api-port 8000 --register-demo-tasks")
        return

    task_metrics = metrics.get("tasks", {})
    counts = task_metrics.get("counts", {})
    peer_summary = metrics.get("peers", {})
    resources = status.get("resources", {})

    # Top KPI row
    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric("Local Node", status["node_id"][:14], "online" if status.get("running") else "stopped")
    k2.metric(
        "Registered Peers",
        peer_summary.get("total", status.get("peer_count", 0)),
        f"{peer_summary.get('online', 0)} online / {peer_summary.get('offline', 0)} offline",
    )
    k3.metric("Node CPU", f"{resources.get('cpu_percent', 0.0):.1f}%")
    k4.metric("Node Memory", f"{resources.get('memory_percent', 0.0):.1f}%")
    k5.metric(
        "Tasks (Done / Fail)",
        f"{counts.get('completed', 0)} / {counts.get('failed', 0)}",
        f"{task_metrics.get('active', 0)} active",
    )
    k6.metric(
        "Success Rate",
        f"{task_metrics.get('success_rate', 0.0):.1f}%",
        f"avg {task_metrics.get('avg_latency_ms', 0.0):.2f} ms",
    )

    tab_cluster, tab_topology, tab_tasks, tab_submit = st.tabs(
        ["Cluster & Resources", "Topology & DHT", "Tasks & Diagnostics", "Submit & Scheduler"]
    )

    with tab_cluster:
        c_left, c_right = st.columns([2, 1])
        with c_left:
            st.subheader("Registered Peers & Health")
            if peers:
                peer_df = pd.DataFrame(peers)
                st.dataframe(peer_df, use_container_width=True)
            else:
                st.info("No peers registered yet. Start another node or connect via the sidebar.")

            if peers:
                chart_rows = [
                    {
                        "node_id": p["node_id"][:14],
                        "CPU %": p.get("cpu_percent") or 0.0,
                        "Memory %": p.get("memory_percent") or 0.0,
                        "Active Tasks": p.get("active_tasks") or 0,
                    }
                    for p in peers
                ]
                chart_df = pd.DataFrame(chart_rows).set_index("node_id")
                st.subheader("Worker Utilization")
                st.bar_chart(chart_df[["CPU %", "Memory %"]])
        with c_right:
            st.subheader("Local Node Telemetry")
            st.json(
                {
                    "host": status.get("host"),
                    "port": status.get("port"),
                    "active_tasks": status.get("active_tasks"),
                    "max_concurrent_tasks": status.get("max_concurrent_tasks"),
                    "capabilities": status.get("capabilities", []),
                    "registered_tasks": status.get("registered_tasks", []),
                    "resources": resources,
                }
            )

    with tab_topology:
        st.subheader("Live P2P Topology")
        st.markdown(build_topology_svg(topology), unsafe_allow_html=True)
        t1, t2 = st.columns(2)
        with t1:
            st.subheader("DHT Routing & Storage")
            st.json(dht_stats)
        with t2:
            st.subheader("Topology Links")
            st.dataframe(topology.get("edges", []), use_container_width=True)

    with tab_tasks:
        st.subheader("Execution Statistics & Distribution")
        m1, m2 = st.columns(2)
        with m1:
            by_exec = task_metrics.get("by_executor", {})
            if by_exec:
                st.caption("Tasks by Executor")
                st.bar_chart(pd.Series(by_exec, name="Tasks"))
            else:
                st.info("No executed tasks recorded yet.")
        with m2:
            if counts:
                st.caption("Tasks by Lifecycle Status")
                st.bar_chart(pd.Series(counts, name="Count"))

        st.subheader("Task Execution History")
        status_filter = st.selectbox(
            "Filter by status",
            ["all", "pending", "scheduled", "running", "completed", "failed", "timed_out", "cancelled"],
        )
        filtered = tasks if status_filter == "all" else [t for t in tasks if t.get("status") == status_filter]
        if filtered:
            st.dataframe(pd.DataFrame(filtered), use_container_width=True)
        else:
            st.info("No tasks matching the selected filter.")

        active_tasks = [t for t in tasks if t.get("status") in {"pending", "scheduled", "running"}]
        if active_tasks:
            cancel_id = st.selectbox("Cancel an active task", [t["task_id"] for t in active_tasks])
            if st.button("Cancel Selected Task"):
                resp = post_api(api, f"/tasks/{cancel_id}/cancel", api_key=api_key)
                if resp.ok:
                    st.success(f"Cancelled {cancel_id}")
                    st.rerun()
                else:
                    st.error(resp.text)

        failed_tasks = [t for t in tasks if t.get("status") in {"failed", "timed_out"}]
        if failed_tasks:
            with st.expander("Failure Diagnostics", expanded=True):
                for item in failed_tasks[:10]:
                    st.error(
                        f"[{item['status']}] {item['operation']} ({item['task_id'][:10]}...) "
                        f"executor={item.get('executor')} attempts={item.get('attempts')} "
                        f"error={item.get('error')}"
                    )

    with tab_submit:
        s_left, s_right = st.columns(2)
        with s_left:
            st.subheader("Submit Task")
            available_ops = status.get("registered_tasks") or ["add", "multiply", "divide"]
            operation = st.selectbox("Operation", available_ops)
            values = st.text_input("Arguments (comma-separated)", "10,20,30")
            c1, c2, c3 = st.columns(3)
            priority = c1.selectbox("Priority", [1, 2, 3, 4], index=1)
            retries = c2.number_input("Max Retries", min_value=1, max_value=10, value=3)
            strategy = c3.selectbox("Strategy", ["least_cpu", "weighted"])
            idem_key = st.text_input("Idempotency Key (optional)", "")

            if st.button("Submit Task"):
                try:
                    parsed_args = [
                        float(p.strip()) if "." in p else int(p.strip())
                        for p in values.split(",")
                        if p.strip()
                    ]
                    payload = {
                        "operation": operation,
                        "args": parsed_args,
                        "priority": int(priority),
                        "retries": int(retries),
                        "strategy": strategy,
                    }
                    if idem_key.strip():
                        payload["idempotency_key"] = idem_key.strip()
                    result = post_api(api, "/tasks", payload, api_key=api_key)
                    if not result.ok:
                        st.error(f"HTTP {result.status_code}: {result.text}")
                    else:
                        body = result.json()
                        mode = body.get("execution_mode", "unknown")
                        exec_id = (body.get("task") or {}).get("executor", "unknown")
                        st.success(f"Result: {body['result']} | mode={mode} | executor={exec_id}")
                except (requests.RequestException, ValueError, TypeError) as exc:
                    st.error(f"Submission error: {exc}")

        with s_right:
            st.subheader("Scheduler Decision Preview")
            try:
                explain = fetch_api(
                    api,
                    f"/scheduler/explain?strategy={strategy}",
                    api_key=api_key,
                )
                st.json(explain)
            except Exception as exc:
                st.warning(f"Could not fetch scheduler preview: {exc}")

    st.caption(
        "Demo control plane: keep bound to localhost unless protected by an API key and TLS reverse proxy."
    )

    if auto_refresh:
        time.sleep(refresh_seconds)
        st.rerun()


if __name__ == "__main__":
    render_dashboard()
else:
    try:
        import streamlit as _st
        if _st.runtime.exists():
            render_dashboard()
    except Exception:
        pass
