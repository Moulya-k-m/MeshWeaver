"""Versioned, newline-framed MeshWeaver wire protocol."""
import uuid
from meshweaver.serialization import serialize, deserialize

PROTOCOL_VERSION = 1


def create_message(message_type, sender, payload):
    return {"version": PROTOCOL_VERSION, "type": message_type,
            "id": uuid.uuid4().hex, "sender": sender, "payload": payload}


def encode_message(message):
    validate_message(message)
    return serialize(message) + "\n"


def decode_message(data):
    message = deserialize(data)
    validate_message(message)
    return message


def validate_message(message):
    if not isinstance(message, dict):
        raise ValueError("Message must be a dictionary")
    for field in ("type", "id", "sender", "payload"):
        if field not in message:
            raise ValueError(f"Missing required field: {field}")
    for field in ("type", "id", "sender"):
        if not isinstance(message[field], str) or not message[field].strip():
            raise ValueError(f"{field} must be a non-empty string")
    version = message.get("version", PROTOCOL_VERSION)  # legacy compatibility
    if version != PROTOCOL_VERSION:
        raise ValueError(f"Unsupported protocol version: {version}")
    return True
