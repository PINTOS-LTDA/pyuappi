import asyncio
import time
from collections.abc import Awaitable, Callable
from email.utils import parsedate_to_datetime
from typing import ClassVar

from ..errors import RateLimitError
from .routes import ROUTES


def retry_delay(value: str | None) -> float:
    if value:
        value = value.strip()
        try:
            if value.isascii() and value.isdecimal():
                return float(int(value))
            date = parsedate_to_datetime(value)
            if date.tzinfo is not None:
                return max(0.0, date.timestamp() - time.time())
        except (ValueError, OverflowError, TypeError, OSError):
            pass
    return 60.0


class Limits:
    """All checks and reservations are synchronous within one event loop."""

    intervals: ClassVar[dict[str, float]] = {key: 60 / route.rpm for key, route in ROUTES.items()}

    def __init__(
        self,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self.clock = clock
        self.sleep = sleep
        self._next = dict.fromkeys(self.intervals, 0.0)

    def pause(self, operation: str, delay: float) -> float:
        now = self.clock()
        self._next[operation] = max(self._next[operation], now + delay)
        return self._next[operation] - now

    def check_deadline(self, operation: str, deadline: float) -> None:
        if self._next[operation] >= deadline:
            raise RateLimitError(
                operation, retry_after=max(0.0, self._next[operation] - self.clock())
            )

    async def acquire(self, operation: str, deadline: float) -> None:
        while True:
            self.check_deadline(operation, deadline)
            now = self.clock()
            if now >= deadline:
                raise TimeoutError
            remaining = self._next[operation] - now
            if remaining <= 0:
                self._next[operation] = now + self.intervals[operation]
                return
            await self.sleep(remaining)
