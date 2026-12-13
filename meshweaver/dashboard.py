"""Streamlit dashboard for a MeshWeaver Control API."""
import os
import requests
import streamlit as st

st.set_page_config(page_title="MeshWeaver Monitor", page_icon="🕸️", layout="wide")
st.title("🕸️ MeshWeaver — Network Monitor")
st.caption("Live view of the node connected to the MeshWeaver Control API")
api = st.sidebar.text_input("Control API URL", os.getenv("MESHWEAVER_API", "http://127.0.0.1:8000")).rstrip("/")


def get(path):
    response = requests.get(api + path, timeout=3)
    response.raise_for_status()
    return response.json()

try:
    status = get("/status")
    peers = get("/peers")
    tasks = get("/tasks")
    a, b, c, d = st.columns(4)
    a.metric("Node", status["node_id"][:12])
    b.metric("Peers", status["peer_count"])
    c.metric("CPU", f"{status['resources']['cpu_percent']:.1f}%")
    d.metric("RAM", f"{status['resources']['memory_percent']:.1f}%")
    st.subheader("Known peers")
    st.dataframe(peers, use_container_width=True)
    st.subheader("Task history")
    st.dataframe(tasks, use_container_width=True)
    with st.expander("Submit a built-in demo task"):
        operation = st.selectbox("Operation", ["add", "multiply", "divide"])
        values = st.text_input("Numbers (comma-separated)", "10,20")
        if st.button("Submit task"):
            try:
                args = [float(part.strip()) for part in values.split(",") if part.strip()]
                result = requests.post(api + "/tasks", json={"operation": operation, "args": args}, timeout=35)
                if not result.ok:
                    try:
                        detail = result.json()
                    except ValueError:
                        detail = result.text
                    st.error(f"Task submission failed (HTTP {result.status_code}): {detail}")
                else:
                    payload = result.json()
                    mode = payload.get("execution_mode", "unknown")
                    if mode == "local":
                        st.success(f"Result: {payload['result']} · Executed locally (single-node mode)")
                    else:
                        st.success(f"Result: {payload['result']} · Submitted through peer routing")
                    st.rerun()
            except requests.RequestException as exc:
                st.error(f"Could not submit task: {exc}")
            except (TypeError, ValueError, KeyError) as exc:
                st.error(f"Invalid task input or response: {exc}")
except Exception as exc:
    st.error(f"Cannot reach {api}. Start a node and its Control API first. Details: {exc}")

st.caption("Demo control plane: keep the API bound to localhost unless protected by authentication and TLS.")
