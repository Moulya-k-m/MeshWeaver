"""Async TCP client for MeshWeaver nodes."""
import asyncio

from meshweaver.protocol import decode_message, encode_message, read_bounded_line
from meshweaver.serialization import MAX_MESSAGE_BYTES


class MeshClient:
    def __init__(self, host, port, timeout=10, auth_token=None):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.auth_token = auth_token
        self.reader = None
        self.writer = None

    async def __aenter__(self):
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc, tb):
        await self.close()

    async def connect(self):
        self.reader, self.writer = await asyncio.wait_for(
            asyncio.open_connection(
                self.host,
                self.port,
                limit=MAX_MESSAGE_BYTES + 1024,
            ),
            timeout=self.timeout,
        )

    async def send(self, message):
        if not self.writer or self.writer.is_closing():
            raise ConnectionError("Client is not connected")

        data = encode_message(message)
        self.writer.write(data.encode("utf-8"))
        await asyncio.wait_for(
            self.writer.drain(),
            timeout=self.timeout,
        )

    async def receive(self):
        if not self.reader:
            raise ConnectionError("Client is not connected")

        data = await read_bounded_line(
            self.reader,
            max_bytes=MAX_MESSAGE_BYTES,
            timeout=self.timeout,
        )

        if not data:
            raise ConnectionError("Server disconnected")

        return decode_message(data.decode("utf-8").strip(), auth_token=self.auth_token)

    async def close(self):
        if self.writer:
            writer = self.writer
            self.reader = None
            self.writer = None
            writer.close()
            try:
                await writer.wait_closed()
            except (OSError, asyncio.CancelledError):
                pass
