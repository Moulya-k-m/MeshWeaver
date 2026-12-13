"""Safe JSON-only wire serialization for MeshWeaver."""
import json

MAX_MESSAGE_BYTES = 1_048_576  # 1 MiB


def serialize(message):
    """Convert JSON-compatible data into a compact JSON string."""
    try:
        data = json.dumps(message, separators=(",", ":"), ensure_ascii=False)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Message is not JSON serializable: {exc}") from exc
    if len(data.encode("utf-8")) > MAX_MESSAGE_BYTES:
        raise ValueError("Message exceeds the 1 MiB protocol limit")
    return data


def deserialize(data):
    """Decode JSON while enforcing the protocol size limit."""
    if isinstance(data, bytes):
        size = len(data)
        data = data.decode("utf-8")
    elif isinstance(data, str):
        size = len(data.encode("utf-8"))
    else:
        raise TypeError("Serialized data must be str or bytes")
    if size > MAX_MESSAGE_BYTES:
        raise ValueError("Message exceeds the 1 MiB protocol limit")
    return json.loads(data)
