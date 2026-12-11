
import hashlib
import hmac
import json
import os
import time
import uuid

MAX_AGE = 10.0

SECRET = os.environ.get("MESHWEAVER_SECRET", "").encode()

if not SECRET:
    raise RuntimeError(
        "MESHWEAVER_SECRET environment variable is not set."
    )


def _mac(msg: dict) -> str:
    body = json.dumps(
        msg,
        sort_keys=True,
        separators=(",", ":")
    ).encode()

    return hmac.new(
        SECRET,
        body,
        hashlib.sha256
    ).hexdigest()


def sign(msg: dict) -> dict:
    """Sign a message with a unique message ID and timestamp."""

    out = dict(msg)

    out.pop("sig", None)

    # Generate a fresh ID for every signed transmission.
    out["message_id"] = uuid.uuid4().hex
    out["ts"] = time.time()

    out["sig"] = _mac(out)

    return out


def verify(msg) -> bool:
    """Verify message signature, ID and timestamp."""

    if not isinstance(msg, dict):
        return False

    if "sig" not in msg or "ts" not in msg:
        return False

    message_id = msg.get("message_id")

    if (
        not isinstance(message_id, str)
        or not message_id.strip()
        or len(message_id) > 128
    ):
        return False

    sig = msg["sig"]

    if not isinstance(sig, str):
        return False

    body = {
        key: value
        for key, value in msg.items()
        if key != "sig"
    }

    expected = _mac(body)

    if not hmac.compare_digest(sig, expected):
        return False

    try:
        timestamp = float(msg["ts"])

        if not (float("-inf") < timestamp < float("inf")):
            return False

        return abs(time.time() - timestamp) <= MAX_AGE

    except (TypeError, ValueError):
        return False
