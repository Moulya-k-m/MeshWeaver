
from day32_wk6.replay_protection import ReplayProtection


def test_replay_detection_survives_node_restart(tmp_path):
    journal = tmp_path / "replay.jsonl"

    node1 = ReplayProtection(
        ttl=10,
        journal_path=journal
    )

    assert node1.check_and_register("message-001") is True

    # Simulate node restart.
    node2 = ReplayProtection(
        ttl=10,
        journal_path=journal
    )

    assert node2.check_and_register("message-001") is False
    assert node2.check_and_register("message-002") is True


def test_expired_message_is_accepted_after_restart(tmp_path):
    journal = tmp_path / "replay.jsonl"

    node1 = ReplayProtection(
        ttl=0.05,
        journal_path=journal
    )

    assert node1.check_and_register("message-001") is True

    import time
    time.sleep(0.08)

    node2 = ReplayProtection(
        ttl=0.05,
        journal_path=journal
    )

    assert node2.check_and_register("message-001") is True
