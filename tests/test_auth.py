import asyncio
import json

import httpx

from pyuappi import AuthenticationError, InvalidResponseError
from tests.helpers import Case, auth, ok


class AuthTests(Case):
    async def test_first_use_and_reuse(self):
        client = self.client(auth(), ok(), ok())
        await asyncio.gather(client.brands.get_by_id(7), client.brands.get_by_code("0012"))
        login, *reads = self.requests
        self.assertEqual(login.url.path, "/store/api/v2/auth")
        self.assertEqual(login.method, "POST")
        self.assertEqual(
            json.loads(login.content), {"apiKey": "private-key", "secretKey": "private-secret"}
        )
        self.assertNotIn("Authorization", login.headers)
        for request in self.requests:
            self.assertEqual(request.headers["App-Token"], "wapstore")
            self.assertIn("pyuappi", request.headers["User-Agent"])
        for request in reads:
            self.assertEqual(request.headers["Authorization"], "Bearer first")

    async def test_delayed_401_reuses_replacement(self):
        both = asyncio.Event()
        replacement_used = asyncio.Event()
        logins = 0
        stale = 0

        async def handler(req):
            nonlocal logins, stale
            if req.method == "POST":
                logins += 1
                return auth(str(logins))
            if req.headers["Authorization"] == "Bearer 1":
                stale += 1
                if stale == 1:
                    await both.wait()
                else:
                    both.set()
                    await replacement_used.wait()
                return httpx.Response(401)
            replacement_used.set()
            return ok()

        client = self.client(handler=handler, timeout=10)
        async with asyncio.timeout(1):
            await asyncio.gather(*(client.brands.get_by_id(i) for i in (1, 2)))
        self.assertEqual(logins, 2)
        self.assertEqual(stale, 2)

    async def test_cancelled_waiter(self):
        started = asyncio.Event()
        release = asyncio.Event()

        async def handler(req):
            if req.method == "POST":
                started.set()
                await release.wait()
                return auth()
            return ok()

        client = self.client(handler=handler)
        one = asyncio.create_task(client.brands.get_by_id(1))
        two = asyncio.create_task(client.brands.get_by_id(2))
        await started.wait()
        one.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await one
        release.set()
        await two
        self.assertEqual(len(self.requests), 2)

    async def test_shared_failure_then_recovery(self):
        client = self.client(httpx.Response(401), auth(), ok())
        results = await asyncio.gather(
            *(client.brands.get_by_id(i) for i in (1, 2)), return_exceptions=True
        )
        self.assertTrue(all(isinstance(e, AuthenticationError) for e in results))
        self.assertEqual(len(self.requests), 1)
        await client.brands.get_by_id(3)

    async def test_second_401_stops(self):
        client = self.client(auth(), httpx.Response(401), auth("new"), httpx.Response(401))
        with self.assertRaises(AuthenticationError):
            await client.brands.get_by_id(7)
        self.assertEqual(self.times, [0, 0, 2, 2])

    async def test_bad_token(self):
        for token in (None, "", "a\nb"):
            client = self.client(auth(token))
            with self.assertRaises(InvalidResponseError):
                await client.brands.get_by_id(7)

    async def test_close_during_auth(self):
        started = asyncio.Event()

        async def handler(req):
            started.set()
            await asyncio.Event().wait()

        client = self.client(handler=handler)
        task = asyncio.create_task(client.brands.get_by_id(7))
        await started.wait()
        await client.aclose()
        with self.assertRaises(asyncio.CancelledError):
            await task

    async def test_concurrent_401s_share_renewal(self):
        both = asyncio.Event()
        stale = 0
        logins = 0

        async def handler(req):
            nonlocal stale, logins
            if req.method == "POST":
                logins += 1
                return auth(str(logins))
            if req.headers["Authorization"] == "Bearer 1":
                stale += 1
                if stale == 2:
                    both.set()
                await both.wait()
                return httpx.Response(401)
            return ok()

        client = self.client(handler=handler)
        async with asyncio.timeout(1):
            await asyncio.gather(*(client.brands.get_by_id(i) for i in (1, 2)))
        self.assertEqual(logins, 2)
        self.assertEqual(stale, 2)
