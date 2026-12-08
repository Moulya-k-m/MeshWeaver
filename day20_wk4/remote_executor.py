

"""
Day 20 - Remote Executor
Submits serialized Python functions to a MeshWeaver node.

Day 29 enhancement:
Uses a unique request ID for duplicate submission protection.
"""

import asyncio
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(ROOT / "day7_wk1"))
sys.path.insert(0, str(ROOT / "day5_wk1"))

from framing import read_msg, write_msg
from security import sign, verify
from serializer import serialize_call


class RemoteExecutor:

    def __init__(self, poll_interval=0.5, max_attempts=20):
        self.poll_interval = poll_interval
        self.max_attempts = max_attempts

    def __call__(self, *, host, tcp_port, task, args=(), kwargs=None):

        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(
                self.execute(
                    host=host,
                    tcp_port=tcp_port,
                    task=task,
                    args=args,
                    kwargs=kwargs or {},
                )
            )

        raise RuntimeError(
            "Use execute() when already inside an asyncio event loop"
        )

    async def execute(
        self, *, host, tcp_port, task, args=(), kwargs=None
    ):

        # Day 29: Generate one stable ID for this submission.
        request_id = uuid.uuid4().hex

        encoded = serialize_call(
            task,
            args=args,
            kwargs=kwargs or {},
        )

        response = await self._send_request(
            host,
            tcp_port,
            {
                "type": "SUBMIT_TASK",
                "request_id": request_id,
                "payload": {
                    "operation": "REMOTE_CALL",
                    "encoded": encoded,
                },
            },
        )

        if response.get("type") != "TASK_ACCEPTED":
            raise RuntimeError(
                f"Task submission failed: {response}"
            )

        task_id = response.get("task_id")

        if not task_id:
            raise RuntimeError("Missing task ID in acceptance response")

        for attempt in range(self.max_attempts):

            result = await self._send_request(
                host,
                tcp_port,
                {
                    "type": "GET_RESULT",
                    "task_id": task_id,
                },
            )

            status = result.get("status")

            if status == "COMPLETED":
                task_result = result.get("result")

                if not isinstance(task_result, dict):
                    raise RuntimeError("Invalid remote result")

                if not task_result.get("ok"):
                    raise RuntimeError(
                        task_result.get("error", "Remote task failed")
                    )

                return task_result.get("value")

            if status == "FAILED":
                raise RuntimeError(
                    f"Remote task failed: {result.get('error')}"
                )

            if result.get("type") == "RESULT_NOT_FOUND":
                raise RuntimeError(
                    f"Remote task {task_id} not found"
                )

            if attempt < self.max_attempts - 1:
                await asyncio.sleep(self.poll_interval)

        raise TimeoutError(
            f"Task {task_id} did not complete in time"
        )

    async def _send_request(self, host, tcp_port, message):

        reader, writer = await asyncio.open_connection(
            host,
            tcp_port,
        )

        try:
            await write_msg(writer, sign(message))
            response = await read_msg(reader)

            if not verify(response):
                raise ConnectionError(
                    "Invalid response signature"
                )

            return response

        finally:
            writer.close()
            await writer.wait_closed()
