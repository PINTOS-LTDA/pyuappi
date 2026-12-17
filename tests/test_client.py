import asyncio

import httpx

from pyuappi import (
    APIError,
    InvalidResponseError,
    PermissionDeniedError,
    RequestTimeoutError,
    TransportError,
    UappiClient,
)
from tests.helpers import Case, auth, ok


class ClientTests(Case):
    async def test_configuration(self):
        for url in (
            "http://store",
            "https://key@store",
            "https://store?q=1",
            "https://store/#x",
            "",
        ):
            with self.assertRaises(ValueError):
                UappiClient(base_url=url, api_key="a", secret_key="b")
        for timeout in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                UappiClient(base_url="https://store", api_key="a", secret_key="b", timeout=timeout)

    async def test_isolation_and_close(self):
        async with self.client(auth("one"), ok(), ok()) as one:
            await one.brands.get_by_id(1)
            async with self.client(auth("two"), ok()) as two:
                await two.brands.get_by_id(1)
            await one.brands.get_by_id(2)
            self.assertEqual(
                [r.headers.get("Authorization") for r in self.requests],
                [None, "Bearer one", None, "Bearer two", "Bearer one"],
            )
            self.assertEqual(self.times, [0, 0, 0, 0, 1])
        await one.aclose()
        with self.assertRaises(RuntimeError):
            await one.brands.get_by_id(3)

    async def test_deadline(self):
        async def handler(req):
            if req.method == "POST":
                return auth()
            await asyncio.Event().wait()

        client = self.client(handler=handler, timeout=0.05)
        with self.assertRaises(RequestTimeoutError):
            await client.brands.get_by_id(1)
        self.assertEqual(len(self.requests), 2)

    async def test_status_and_redaction(self):
        for status, error in [(403, PermissionDeniedError), (302, APIError), (500, APIError)]:
            start = len(self.requests)
            response = httpx.Response(
                status,
                headers={"Request-Id": "r1", "Location": "https://other.invalid"},
                text="private-secret",
            )
            client = self.client(auth(), response)
            with self.assertRaises(error) as ctx:
                await client.brands.get_by_code("private-code")
            self.assertEqual(ctx.exception.request_id, "r1")
            self.assertEqual(ctx.exception.status, status)
            self.assertNotIn("private", str(ctx.exception))
            self.assertEqual(len(self.requests) - start, 2)

    async def test_transport_error(self):
        async def fail(req):
            raise httpx.ConnectError("private-secret")

        client = self.client(handler=fail)
        with self.assertRaises(TransportError) as ctx:
            await client.brands.get_by_id(1)
        self.assertNotIn("private", str(ctx.exception))

    async def test_bad_json(self):
        client = self.client(auth(), httpx.Response(200, text="<html>"))
        with self.assertRaises(InvalidResponseError):
            await client.brands.get_by_id(1)
