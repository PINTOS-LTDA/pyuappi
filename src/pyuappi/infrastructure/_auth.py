import asyncio
from collections.abc import Awaitable, Callable


class Tokens:
    """A single shared sign-in per event loop. Each issuance has a unique version."""

    def __init__(self, issue: Callable[[], Awaitable[str]]):
        self._issue = issue
        self._pending: asyncio.Task[None] | None = None
        self._version = 0
        self.current: tuple[int, str] | None = None
        self._closed = False

    async def _refresh(self) -> None:
        token = await self._issue()
        self._version += 1
        self.current = self._version, token

    def _finished(self, task: asyncio.Task[None]) -> None:
        if self._pending is task:
            self._pending = None
        if not task.cancelled():
            task.exception()  # Observe failures even if all waiters cancelled.

    @property
    def needs_sign_in(self) -> bool:
        return self.current is None and (self._pending is None or self._pending.done())

    async def ensure_token(self) -> None:
        while self.current is None:
            if self._closed:
                raise RuntimeError("Client closed")
            # No await between checking and publishing the shared task.
            task = self._pending
            if task is None or task.done():
                task = asyncio.create_task(self._refresh())
                self._pending = task
                task.add_done_callback(self._finished)
            await asyncio.shield(task)

    def invalidate(self, version: int) -> None:
        if self.current is not None and self.current[0] == version:
            self.current = None

    async def close(self) -> None:
        self._closed = True
        task = self._pending
        if task is not None:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        self.current = None
