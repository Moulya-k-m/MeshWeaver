
import threading
import time

import pytest

from day32_wk6.replay_protection import ReplayProtection


def test_new_message_is_accepted():
    guard = ReplayProtection()

    assert guard.check_and_register("msg-001") is True


def test_duplicate_message_is_rejected():
    guard = ReplayProtection()

    assert guard.check_and_register("msg-001") is True
    assert guard.check_and_register("msg-001") is False


def test_different_messages_are_accepted():
    guard = ReplayProtection()

    assert guard.check_and_register("msg-001") is True
    assert guard.check_and_register("msg-002") is True


def test_expired_message_can_be_accepted_again():
    guard = ReplayProtection(ttl=0.05)

    assert guard.check_and_register("msg-001") is True

    time.sleep(0.08)

    assert guard.check_and_register("msg-001") is True


def test_cleanup_removes_expired_messages():
    guard = ReplayProtection(ttl=0.05)

    guard.check_and_register("msg-001")

    time.sleep(0.08)
    guard.cleanup()

    assert guard.count() == 0


@pytest.mark.parametrize(
    "message_id",
    ["", "   ", None, 123, True, "x" * 129],
)
def test_invalid_message_ids_are_rejected(message_id):
    guard = ReplayProtection()

    assert guard.check_and_register(message_id) is False


def test_max_entries_limit():
    guard = ReplayProtection(max_entries=2)

    assert guard.check_and_register("msg-001") is True
    assert guard.check_and_register("msg-002") is True
    assert guard.check_and_register("msg-003") is False


def test_concurrent_duplicate_messages_are_rejected():
    guard = ReplayProtection()

    results = []
    barrier = threading.Barrier(10)

    def register():
        barrier.wait()
        results.append(
            guard.check_and_register("same-message")
        )

    threads = [
        threading.Thread(target=register)
        for _ in range(10)
    ]

    for thread in threads:
        thread.start()

    for thread in threads:
        thread.join()

    assert results.count(True) == 1
    assert results.count(False) == 9

def test_replay_detection_survives_restart(tmp_path):
    journal = tmp_path / "replay.jsonl"

    first = ReplayProtection(
        ttl=10,
        journal_path=journal
    )

    assert first.check_and_register("persistent-msg") is True

    # Simulate restarting the node.
    second = ReplayProtection(
        ttl=10,
        journal_path=journal
    )

    assert second.check_and_register("persistent-msg") is False
    assert second.check_and_register("new-msg") is True

