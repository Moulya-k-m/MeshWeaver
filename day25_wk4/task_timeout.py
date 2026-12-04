import asyncio


class TaskTimeoutManager:

    def __init__(self, task_store, timeout_seconds=30):
        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, (int, float))
            or timeout_seconds <= 0
        ):
            raise ValueError("timeout_seconds must be positive")

        self.task_store = task_store
        self.timeout_seconds = timeout_seconds

    async def check_once(self):
        return await self.task_store.requeue_timed_out(
            self.timeout_seconds
        )

    async def run(self, interval=1.0, stop_event=None):
        if interval <= 0:
            raise ValueError("interval must be positive")

        while stop_event is None or not stop_event.is_set():
            await self.check_once()

            if stop_event is None:
                await asyncio.sleep(interval)
            else:
                try:
                    await asyncio.wait_for(
                        stop_event.wait(),
                        timeout=interval
                    )
                except asyncio.TimeoutError:
                    pass