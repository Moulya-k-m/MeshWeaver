"""Safe JSON-only wire serialization for MeshWeaver."""
import json

MAX_MESSAGE_BYTES = 1_048_576  # 1 MiB


def _reject_nonfinite(constant):
    raise ValueError(f"Invalid JSON numeric constant: {constant}")


def serialize(message):
    """Convert JSON-compatible data into a compact JSON string."""
    try:
        data = json.dumps(
            message,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Message is not JSON serializable: {exc}") from exc
    if len(data.encode("utf-8")) > MAX_MESSAGE_BYTES:
        raise ValueError("Message exceeds the 1 MiB protocol limit")
    return data


def deserialize(data):
    """Decode JSON while enforcing the protocol size limit."""
    if isinstance(data, bytes):
        size = len(data)
        try:
            data = data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError(f"Message is not valid UTF-8: {exc}") from exc
    elif isinstance(data, str):
        size = len(data.encode("utf-8"))
    else:
        raise TypeError("Serialized data must be str or bytes")
    if size > MAX_MESSAGE_BYTES:
        raise ValueError("Message exceeds the 1 MiB protocol limit")
    try:
        return json.loads(data, parse_constant=_reject_nonfinite)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON payload: {exc}") from exc
