
import asyncio
from datetime import datetime

import streamlit as st

from framing import read_msg, write_msg
from security import sign, verify


# ---------------- CONFIGURATION ----------------

NODES = {
    "NODE_A": 8001,
    "NODE_B": 8002,
    "NODE_C": 8003,
}


st.set_page_config(
    page_title="MeshWeaver | Network Monitor",
    page_icon="🌐",
    layout="wide"
)


# ---------------- NETWORK COMMUNICATION ----------------

async def ask(port, request):
    reader = None
    writer = None

    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection("127.0.0.1", port),
            timeout=3
        )

        await write_msg(writer, sign(request))

        response = await asyncio.wait_for(
            read_msg(reader),
            timeout=3
        )

        if not verify(response):
            raise ValueError("Response authentication failed")

        return response

    except Exception as error:
        return {"error": str(error)}

    finally:
        if writer:
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass


async def collect_data():
    results = {}

    for node_id, port in NODES.items():

        status, peers = await asyncio.gather(
            ask(port, {"type": "STATUS"}),
            ask(port, {"type": "PEERS"})
        )

        results[node_id] = {
            "port": port,
            "status": status,
            "peers": peers
        }

    return results


# ---------------- CUSTOM DESIGN ----------------

st.markdown("""
<style>

.stApp {
    background: linear-gradient(135deg, #080f1e, #101c33);
    color: #e5e7eb;
}

.block-container {
    padding-top: 2rem;
    padding-bottom: 2rem;
    max-width: 1450px;
}

h1, h2, h3 {
    color: #f8fafc !important;
    font-weight: 700;
}

h1 {
    letter-spacing: 1px;
}

[data-testid="stMetric"] {
    background: #15243d;
    border: 1px solid #294365;
    padding: 18px;
    border-radius: 14px;
    box-shadow: 0 4px 14px rgba(0,0,0,0.18);
}

[data-testid="stMetricValue"] {
    color: #38bdf8;
    font-weight: 700;
}

[data-testid="stMetricLabel"] {
    color: #b8c7dc;
}

div[data-testid="stExpander"] {
    background: #142139;
    border-radius: 12px;
    border: 1px solid #294365;
}

[data-testid="stVerticalBlockBorderWrapper"] {
    background: #111f36;
    border: 1px solid #294365;
    border-radius: 14px;
    padding: 12px;
}

.stButton button,
.stFormSubmitButton button {
    background: #0284c7;
    color: white;
    border: none;
    border-radius: 9px;
    font-weight: 600;
    padding: 0.5rem 1rem;
}

.stButton button:hover,
.stFormSubmitButton button:hover {
    background: #0369a1;
    color: white;
    border: none;
}

.stProgress > div > div > div > div {
    background-color: #38bdf8;
}

hr {
    border-color: #294365;
}

[data-testid="stAlert"] {
    border-radius: 10px;
}

</style>
""", unsafe_allow_html=True)


# ---------------- HEADER ----------------

st.title("🌐 MeshWeaver")

st.subheader("Decentralized P2P Task Broker")

st.caption(
    "REAL-TIME NETWORK MONITORING  |  "
    "DISTRIBUTED TASK MANAGEMENT"
)

header_col1, header_col2 = st.columns([4, 1])

with header_col2:
    if st.button("🔄 Refresh Network", use_container_width=True):
        st.rerun()

st.caption(
    f"Last refreshed: "
    f"{datetime.now().strftime('%d %b %Y, %I:%M:%S %p')}"
)


# ---------------- FETCH NETWORK DATA ----------------

data = asyncio.run(collect_data())

online = sum(
    1 for item in data.values()
    if "error" not in item["status"]
)

offline = len(NODES) - online

total_peers = sum(
    item["status"].get("peer_count", 0)
    for item in data.values()
    if "error" not in item["status"]
)


# ---------------- NETWORK OVERVIEW ----------------

st.divider()

st.header("📡 Network Overview")

st.caption(
    "Current health and connectivity of the MeshWeaver network."
)

col1, col2, col3, col4 = st.columns(4)

col1.metric("Total Nodes", len(NODES))
col2.metric("Online Nodes", online)
col3.metric("Offline Nodes", offline)
col4.metric("Peer Connections", total_peers)

if offline == 0:
    st.success("🟢 All network nodes are operational.")
else:
    st.warning(f"⚠️ {offline} node(s) are currently offline.")


# ---------------- NODE MONITORING ----------------

st.divider()

st.header("🖥️ Node Monitoring")

st.caption(
    "Live health, resource utilisation and connectivity of all network nodes."
)

columns = st.columns(3)

for column, (node_id, item) in zip(columns, data.items()):

    with column:

        with st.container(border=True):

            st.markdown(f"### ⚙️ {node_id}")

            st.caption(f"TCP PORT : {item['port']}")

            status = item["status"]

            if "error" in status:

                st.error("🔴 NODE OFFLINE")

                st.caption(status["error"])

                continue

            st.success("🟢 NODE ONLINE")

            load = status.get("load", {})
            queue = status.get("queue", {})

            cpu = load.get("cpu", 0)
            ram = load.get("ram", 0)

            st.metric(
                "CPU Usage",
                f"{cpu:.1f}%"
            )

            st.progress(
                min(100, max(0, int(cpu)))
            )

            st.metric(
                "RAM Usage",
                f"{ram:.1f}%"
            )

            st.progress(
                min(100, max(0, int(ram)))
            )

            metric_col1, metric_col2 = st.columns(2)

            metric_col1.metric(
                "Active Tasks",
                load.get("active_tasks", 0)
            )

            metric_col2.metric(
                "Connected Peers",
                status.get("peer_count", 0)
            )

            st.caption(
                f"Uptime: {status.get('uptime_seconds', 0):.1f} seconds"
            )

            with st.expander("📋 Task Queue Details"):

                q1, q2 = st.columns(2)

                q1.metric("Pending", queue.get("PENDING", 0))
                q2.metric("Running", queue.get("RUNNING", 0))

                q3, q4 = st.columns(2)

                q3.metric("Completed", queue.get("COMPLETED", 0))
                q4.metric("Failed", queue.get("FAILED", 0))

            with st.expander("🔗 Peer Information"):

                peers_response = item["peers"]

                if "error" in peers_response:

                    st.warning(
                        "Could not retrieve peer information."
                    )

                else:

                    peers = peers_response.get("peers", [])

                    if peers:

                        for peer in peers:

                            st.write(
                                f"**{peer.get('node_id', 'Unknown')}**"
                                f" — {peer.get('state', 'Unknown')}"
                            )

                    else:
                        st.info("No peers discovered yet.")


# ---------------- NETWORK SUMMARY ----------------

st.divider()

st.header("📊 Task Queue Summary")

st.caption(
    "Combined task statistics across all available nodes."
)

summary = {
    "PENDING": 0,
    "RUNNING": 0,
    "COMPLETED": 0,
    "FAILED": 0
}

for item in data.values():

    status = item["status"]

    if "error" not in status:

        queue = status.get("queue", {})

        for key in summary:
            summary[key] += queue.get(key, 0)


c1, c2, c3, c4 = st.columns(4)

c1.metric("Pending Tasks", summary["PENDING"])
c2.metric("Running Tasks", summary["RUNNING"])
c3.metric("Completed Tasks", summary["COMPLETED"])
c4.metric("Failed Tasks", summary["FAILED"])


# ---------------- TASK MANAGEMENT ----------------

st.divider()

st.header("🚀 Distributed Task Management")

st.caption(
    "Submit computational tasks and execute them across the P2P network."
)

if "tracked_tasks" not in st.session_state:
    st.session_state.tracked_tasks = {}


st.markdown("### 📝 Submit a New Task")

selected_node = st.selectbox(
    "Select submitting node",
    list(NODES.keys())
)

operation = st.selectbox(
    "Choose operation",
    ["ECHO", "ADD", "SUBTRACT", "MULTIPLY", "DIVIDE"]
)


with st.form("task_submission_form"):

    if operation == "ECHO":

        message = st.text_input(
            "Message",
            value="Hello from MeshWeaver Dashboard!"
        )

    else:

        col_a, col_b = st.columns(2)

        with col_a:
            number_a = st.number_input(
                "First number",
                value=20.0
            )

        with col_b:
            number_b = st.number_input(
                "Second number",
                value=30.0
            )

    submit_task = st.form_submit_button(
        "🚀 Submit Distributed Task",
        use_container_width=True
    )

    if submit_task:

        if operation == "ECHO":

            payload = {
                "operation": "ECHO",
                "value": message
            }

        else:

            payload = {
                "operation": operation,
                "a": number_a,
                "b": number_b
            }

        port = NODES[selected_node]

        with st.spinner("Submitting task to the network..."):

            response = asyncio.run(
                ask(
                    port,
                    {
                        "type": "SUBMIT_TASK",
                        "payload": payload
                    }
                )
            )

        if response.get("type") == "TASK_ACCEPTED":

            task_id = response.get("task_id")

            st.session_state.tracked_tasks[task_id] = {
                "task_id": task_id,
                "submitted_from": selected_node,
                "original_port": port,
                "execution_node": response.get("node_id"),
                "forwarded": response.get("forwarded", False),
                "payload": payload,
                "status": "SUBMITTED",
                "result": None
            }

            st.success(
                "Task successfully accepted by MeshWeaver!"
            )

            st.write("**Task ID:**", task_id)

            if response.get("forwarded"):

                st.info(
                    "Task forwarded to another node through load balancing."
                )

            else:

                st.info(
                    "Task accepted for local execution."
                )

        else:

            st.error(
                f"Task submission failed: "
                f"{response.get('error', response)}"
            )


# ---------------- TASK TRACKING ----------------

st.divider()

st.subheader("📋 Submitted Tasks")

if st.session_state.tracked_tasks:

    if st.button(
        "🔄 Refresh All Task Statuses",
        use_container_width=True
    ):

        with st.spinner("Checking task statuses..."):

            for task_id, task in st.session_state.tracked_tasks.items():

                result_response = asyncio.run(
                    ask(
                        task["original_port"],
                        {
                            "type": "GET_RESULT",
                            "task_id": task_id
                        }
                    )
                )

                task["result"] = result_response

                if result_response.get("type") == "RESULT_RESPONSE":

                    task["status"] = result_response.get(
                        "status", "UNKNOWN"
                    )

                elif result_response.get("type") == "RESULT_NOT_FOUND":

                    task["status"] = "NOT FOUND"

                elif result_response.get("type") == "RESULT_UNAVAILABLE":

                    task["status"] = "UNAVAILABLE"

                elif "error" in result_response:

                    task["status"] = "CONNECTION ERROR"

        st.rerun()


    for task_id, task in reversed(
        list(st.session_state.tracked_tasks.items())
    ):

        status = task["status"]

        status_icons = {
            "COMPLETED": "🟢",
            "FAILED": "🔴",
            "RUNNING": "🟡",
            "PENDING": "🟠",
            "SUBMITTED": "🔵"
        }

        icon = status_icons.get(status, "⚪")

        with st.expander(
            f"{icon} Task {task_id} — {status}",
            expanded=False
        ):

            detail_col1, detail_col2 = st.columns(2)

            detail_col1.write(
                f"**Submitted from:** {task['submitted_from']}"
            )

            detail_col2.write(
                f"**Operation:** {task['payload']['operation']}"
            )

            st.write(
                "**Execution node ID:**",
                task["execution_node"]
            )

            st.write(
                "**Forwarded through load balancing:**",
                "Yes" if task["forwarded"] else "No"
            )

            if task["result"] is not None:

                result = task["result"]

                if result.get("type") == "RESULT_RESPONSE":

                    if result.get("status") == "COMPLETED":

                        st.success(
                            "Task completed successfully!"
                        )

                        st.write("**Result:**")

                        st.json(result.get("result"))

                    elif result.get("status") == "FAILED":

                        st.error("Task execution failed.")

                        st.write(
                            result.get("error")
                        )

                    else:

                        st.info(
                            f"Current task status: "
                            f"{result.get('status')}"
                        )

                elif result.get("type") == "RESULT_NOT_FOUND":

                    st.warning("Task result not found.")

                elif result.get("type") == "RESULT_UNAVAILABLE":

                    st.warning(
                        "Execution node is currently unavailable."
                    )

                elif "error" in result:

                    st.error(result["error"])

else:

    st.info(
        "No tasks submitted yet. Submit your first task above."
    )


# ---------------- FOOTER ----------------

st.divider()

st.caption(
    "MeshWeaver | Distributed Systems & Edge Computing"
)

st.caption(
    "Built with Python • AsyncIO • TCP • Streamlit"
)
