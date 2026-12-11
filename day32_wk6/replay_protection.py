
import threading
import time


class ReplayProtection:

    def __init__(self, ttl=10.0, max_entries=10000):
        if isinstance(ttl, bool) or not isinstance(ttl, (int, float)) or ttl <= 0:
            raise ValueError("ttl must be a positive number")

        if isinstance(max_entries, bool) or not isinstance(max_entries, int) or max_entries <= 0:
            raise ValueError("max_entries must be a positive integer")

        self.ttl = float(ttl)
        self.max_entries = max_entries
        self._seen = {}
        self._lock = threading.Lock()

    def check_and_register(self, message_id):
        """Accept a new message ID and reject previously seen IDs."""

        if (
            not isinstance(message_id, str)
            or not message_id.strip()
            or len(message_id) > 128
        ):
            return False

        now = time.monotonic()

        with self._lock:
            self._cleanup(now)

            if message_id in self._seen:
                return False

            if len(self._seen) >= self.max_entries:
                return False

            self._seen[message_id] = now
            return True

    def _cleanup(self, now):
        """Remove expired message IDs."""

        expired = [
            message_id
            for message_id, timestamp in self._seen.items()
            if now - timestamp >= self.ttl
        ]

        for message_id in expired:
            del self._seen[message_id]

    def cleanup(self):
        """Public cleanup operation."""

        with self._lock:
            self._cleanup(time.monotonic())

    def count(self):
        """Return the number of active replay records."""

        with self._lock:
            self._cleanup(time.monotonic())
            return len(self._seen)
