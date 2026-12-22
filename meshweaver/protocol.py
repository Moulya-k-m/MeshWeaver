"""Versioned, newline-framed MeshWeaver wire protocol."""
import asyncio
import hashlib
import hmac
import json
import uuid

from meshweaver.serialization import MAX_MESSAGE_BYTES, deserialize, serialize

PROTOCOL_VERSION = 1
MAX_TYPE_LENGTH = 64
MAX_ID_LENGTH = 128


def _canonical_body(message):
    body = {
        "version": message.get("version", PROTOCOL_VERSION),
        "type": message["type"],
        "id": message["id"],
        "sender": message["sender"],
        "payload": message["payload"],
    }
    return json.dumps(
        body,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def sign_message(message, auth_token):
    """Compute an HMAC-SHA256 signature for a protocol message."""
    if not isinstance(auth_token, str) or not auth_token:
        raise ValueError("auth_token must be a non-empty string")
    return hmac.new(
        auth_token.encode("utf-8"),
        _canonical_body(message),
        hashlib.sha256,
    ).hexdigest()


def verify_message_signature(message, auth_token):
    """Verify the HMAC-SHA256 signature on a protocol message."""
    sig = message.get("sig")
    if not isinstance(sig, str) or not sig:
        return False
    expected = sign_message(message, auth_token)
    return hmac.compare_digest(sig, expected)


def create_message(message_type, sender, payload, auth_token=None):
    message = {
        "version": PROTOCOL_VERSION,
        "type": message_type,
        "id": uuid.uuid4().hex,
        "sender": sender,
        "payload": payload,
    }
    if auth_token is not None:
        message["sig"] = sign_message(message, auth_token)
    return message


def encode_message(message):
    validate_message(message)
    return serialize(message) + "\n"


def decode_message(data, auth_token=None):
    message = deserialize(data)
    validate_message(message)
    if auth_token is not None and not verify_message_signature(message, auth_token):
        raise ValueError("Invalid or missing message authentication signature")
    return message


def validate_message(message):
    if not isinstance(message, dict):
        raise ValueError("Message must be a dictionary")
    for field in ("type", "id", "sender", "payload"):
        if field not in message:
            raise ValueError(f"Missing required field: {field}")
    for field, limit in (("type", MAX_TYPE_LENGTH), ("id", MAX_ID_LENGTH), ("sender", MAX_ID_LENGTH)):
        val = message[field]
        if not isinstance(val, str) or not val.strip():
            raise ValueError(f"{field} must be a non-empty string")
        if len(val) > limit:
            raise ValueError(f"{field} exceeds maximum length of {limit}")
    version = message.get("version", PROTOCOL_VERSION)  # legacy compatibility
    if isinstance(version, bool) or version != PROTOCOL_VERSION:
        raise ValueError(f"Unsupported protocol version: {version}")
    return True


async def read_bounded_line(reader, max_bytes=MAX_MESSAGE_BYTES, timeout=None):
    """Read a single newline-delimited message enforcing a strict byte ceiling."""
    coro = reader.readline()
    try:
        data = await (asyncio.wait_for(coro, timeout=timeout) if timeout is not None else coro)
    except ValueError as exc:
        # StreamReader raises ValueError / LimitOverrunError when line exceeds stream limit
        raise ValueError("Message exceeds the 1 MiB protocol limit") from exc
    if len(data) > max_bytes + 1:
        raise ValueError("Message exceeds the 1 MiB protocol limit")
    return data
