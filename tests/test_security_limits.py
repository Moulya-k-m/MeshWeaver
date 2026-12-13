import pytest
from meshweaver.serialization import serialize, deserialize, MAX_MESSAGE_BYTES
from meshweaver.protocol import create_message, validate_message


def test_wire_message_includes_protocol_version():
    message = create_message("ping", "node-a", {})
    assert message["version"] == 1
    assert validate_message(message)


def test_deserializer_rejects_oversized_input():
    with pytest.raises(ValueError, match="1 MiB"):
        deserialize(" " * (MAX_MESSAGE_BYTES + 1))


def test_serializer_rejects_non_json_objects():
    with pytest.raises(ValueError, match="JSON serializable"):
        serialize({"callable": lambda: None})
