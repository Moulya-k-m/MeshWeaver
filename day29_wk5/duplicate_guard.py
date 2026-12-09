
import asyncio
import json
import os
from collections.abc import Awaitable, Callable


class DuplicateExecutionGuard:

    def __init__(self, journal_path=None):
        self._results = {}
        self._locks = {}
        self._locks_lock = asyncio.Lock()
        self.journal_path = journal_path

        if journal_path:
            self._load()

    def _load(self):
        if not os.path.exists(self.journal_path):
            return

        with open(self.journal_path, "r", encoding="utf-8") as file:
            for line in file:
                try:
                    record = json.loads(line)

                    if (
                        record.get("op") == "cache"
                        and isinstance(record.get("key"), str)
                        and isinstance(record.get("response"), dict)
                        and record["response"].get("type") == "TASK_ACCEPTED"
                    ):
                        self._results[record["key"]] = record["response"]

                except (ValueError, TypeError, KeyError):
                    continue

    def _persist(self, key, response):
        if not self.journal_path:
            return

        directory = os.path.dirname(self.journal_path)
        if directory:
            os.makedirs(directory, exist_ok=True)

        with open(self.journal_path, "a", encoding="utf-8") as file:
            file.write(json.dumps({
                "op": "cache",
                "key": key,
                "response": response,
            }) + "\n")
            file.flush()
            os.fsync(file.fileno())

    async def _get_lock(self, key):
        async with self._locks_lock:
            if key not in self._locks:
                self._locks[key] = asyncio.Lock()
            return self._locks[key]

    async def execute(
        self,
        idempotency_key: str,
        submit: Callable[[], Awaitable[dict]],
    ) -> dict:

        if not isinstance(idempotency_key, str) or not idempotency_key.strip():
            raise ValueError("idempotency_key must be a non-empty string")

        lock = await self._get_lock(idempotency_key)

        async with lock:
            if idempotency_key in self._results:
                return dict(self._results[idempotency_key])

            response = await submit()

            if not isinstance(response, dict):
                raise TypeError("submit must return a dictionary")

            if response.get("type") == "TASK_ACCEPTED":
                self._persist(idempotency_key, response)
                self._results[idempotency_key] = dict(response)

            return dict(response)

    def cached_count(self):
        return len(self._results)
