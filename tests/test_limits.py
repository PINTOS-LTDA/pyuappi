from unittest.mock import patch

import httpx

from pyuappi import RateLimitError
from pyuappi.infrastructure._limits import retry_delay
from tests.helpers import PAGE, Case, auth, ok


def limited(seconds=None):
    headers = {} if seconds is None else {"Retry-After": str(seconds)}
    return httpx.Response(429, headers=headers)


class LimitsTests(Case):
    async def test_budgets_without_headers(self):
        client = self.client(auth(), ok(PAGE), ok(PAGE), ok(), ok())
        await client.brands.list()
        await client.brands.list(offset=100)
        await client.brands.get_by_id(1)
        await client.brands.get_by_code("0012")
        self.assertEqual(self.times, [0, 0, 0.5, 0.5, 1.5])

    async def test_delay_formats(self):
        with patch("pyuappi.infrastructure._limits.time.time", return_value=10):
            self.assertEqual(retry_delay("Thu, 01 Jan 1970 00:00:17 GMT"), 7)
        for bad in (None, "abc", "-10"):
            self.assertEqual(retry_delay(bad), 60)
        self.assertEqual(retry_delay("12"), 12)

    async def test_fallback(self):
        client = self.client(auth(), limited(), ok())
        await client.brands.get_by_id(1)
        self.assertEqual(self.times, [0, 0, 60])

    async def test_auth_and_read_share_retry(self):
        client = self.client(limited(3), auth(), limited(5))
        with self.assertRaises(RateLimitError) as ctx:
            await client.brands.get_by_id(1)
        self.assertEqual(ctx.exception.retry_after, 5)
        self.assertEqual(self.times, [0, 3, 3])

    async def test_retry_does_not_reset_deadline(self):
        client = self.client(auth(), limited(8), httpx.Response(401), limited(4), timeout=10)
        with self.assertRaises(RateLimitError):
            await client.brands.get_by_id(1)
        self.assertEqual(self.times, [0, 0, 8, 8])

    async def test_pause_survives_deadline_and_is_scoped(self):
        client = self.client(
            auth(), limited(20), ok(), ok({"categorias": [], "info": {}}), ok(PAGE), timeout=10
        )
        with self.assertRaises(RateLimitError) as ctx:
            await client.brands.list()
        self.assertEqual((ctx.exception.operation, ctx.exception.status), ("brands.list", 429))
        client._session._limits.pause("brands.list", 2)
        with self.assertRaises(RateLimitError) as ctx:
            await client.brands.list(offset=1)
        self.assertEqual(ctx.exception.operation, "brands.list")
        self.assertEqual(ctx.exception.retry_after, 20)
        await client.brands.get_by_id(1)
        await client.categories.list()
        self.now = 15
        await client.brands.list()
        self.assertEqual(self.times, [0, 0, 0, 0, 20])

    async def test_auth_quota_respects_original_deadline(self):
        client = self.client(auth(), httpx.Response(401), timeout=3)
        client._session._limits.pause("brands.lookup", 2)
        client._session._limits.pause("auth", 0)
        # First login at t=0. Force a later cooldown before the renewal.
        original_sleep = client._session._limits.sleep

        async def sleep(delay):
            await original_sleep(delay)
            client._session._limits.pause("auth", 2)

        client._session._limits.sleep = sleep
        with self.assertRaises(RateLimitError) as ctx:
            await client.brands.get_by_id(1)
        self.assertEqual(ctx.exception.operation, "auth")
        self.assertEqual(self.times, [0, 2])

    async def test_429_cannot_restart_401_allowance(self):
        from pyuappi import AuthenticationError

        client = self.client(
            auth(), httpx.Response(401), auth("b"), limited(5), httpx.Response(401)
        )
        with self.assertRaises(AuthenticationError):
            await client.brands.get_by_id(1)
        self.assertEqual(self.times, [0, 0, 2, 2, 7])
