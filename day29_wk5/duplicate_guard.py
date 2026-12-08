
import asyncio
from collections.abc import Awaitable, Callable


class DuplicateExecutionGuard:
    """
    Prevents repeated submissions with the same idempotency key
    from creating multiple accepted tasks.

    Successful responses are cached for the lifetime of this guard.
    Failed or rejected submissions can be retried.
    """

    def __init__(self):
        self._results = {}
        self._locks = {}
        self._locks_lock = asyncio.Lock()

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
                self._results[idempotency_key] = dict(response)

            return dict(response)

    def cached_count(self):
        return len(self._results)
