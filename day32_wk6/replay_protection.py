
import json
import math
import threading
import time
from pathlib import Path


class ReplayProtection:

    def __init__(self, ttl=10.0, max_entries=10000, journal_path=None):
        if isinstance(ttl, bool) or not isinstance(ttl, (int, float)) or not math.isfinite(ttl) or ttl <= 0:
            raise ValueError("ttl must be a positive number")

        if isinstance(max_entries, bool) or not isinstance(max_entries, int) or max_entries <= 0:
            raise ValueError("max_entries must be a positive integer")

        self.ttl = float(ttl)
        self.max_entries = max_entries
        self.journal_path = Path(journal_path) if journal_path else None
        self._seen = {}
        self._lock = threading.Lock()

        if self.journal_path:
            self.journal_path.parent.mkdir(parents=True, exist_ok=True)
            self._load()

    def _load(self):
        if not self.journal_path.exists():
            return

        now = time.time()

        with self.journal_path.open("r", encoding="utf-8") as file:
            for line in file:
                try:
                    entry = json.loads(line)
                    message_id = entry["message_id"]
                    timestamp = entry["timestamp"]

                    if (
                        isinstance(message_id, str)
                        and message_id.strip()
                        and len(message_id) <= 128
                        and isinstance(timestamp, (int, float))
                        and not isinstance(timestamp, bool)
                        and math.isfinite(timestamp)
                        and 0 <= now - timestamp < self.ttl
                    ):
                        self._seen[message_id] = timestamp

                except (ValueError, TypeError, KeyError):
                    continue

        # Keep only the newest records within capacity.
        self._seen = dict(
            sorted(self._seen.items(), key=lambda item: item[1])[-self.max_entries:]
        )

    def _persist(self, message_id, timestamp):
        if not self.journal_path:
            return

        entry = {
            "message_id": message_id,
            "timestamp": timestamp
        }

        with self.journal_path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(entry) + "\n")
            file.flush()

    def check_and_register(self, message_id):
        if (
            not isinstance(message_id, str)
            or not message_id.strip()
            or len(message_id) > 128
        ):
            return False

        now = time.time()

        with self._lock:
            self._cleanup(now)

            if message_id in self._seen:
                return False

            if len(self._seen) >= self.max_entries:
                return False

            self._persist(message_id, now)
            self._seen[message_id] = now
            return True

    def _cleanup(self, now):
        expired = [
            message_id
            for message_id, timestamp in self._seen.items()
            if now - timestamp >= self.ttl
        ]

        for message_id in expired:
            del self._seen[message_id]

    def cleanup(self):
        with self._lock:
            self._cleanup(time.time())

    def count(self):
        with self._lock:
            self._cleanup(time.time())
            return len(self._seen)
