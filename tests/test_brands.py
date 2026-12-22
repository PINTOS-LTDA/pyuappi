import httpx

from pyuappi import APIError, BrandNotFoundError, InvalidResponseError, RequestTimeoutError
from pyuappi.infrastructure.routes import BRAND_ROUTES, ROUTES
from tests.helpers import BRAND, PAGE, Case, auth, ok


class BrandsTests(Case):
    def test_routes_and_quotas(self):
        self.assertEqual(
            {key: route.rpm for key, route in BRAND_ROUTES.items()},
            {"brands.list": 120, "brands.lookup": 60},
        )
        for key, route in BRAND_ROUTES.items():
            self.assertIs(ROUTES[key], route)
            self.assertEqual((route.method, route.status), ("GET", 200))
        self.assertNotIn("list", ROUTES)
        self.assertNotIn("lookup", ROUTES)

    async def test_page_and_lookups(self):
        page = {
            "marcas": [BRAND],
            "info": {**PAGE["info"], "next": "https://other.invalid", "exibindo": 1, "total": 2},
        }
        client = self.client(auth(), ok(page), ok(), ok(), ok())
        self.assertEqual(await client.brands.list(), page)
        self.assertEqual(await client.brands.get_by_id(7), BRAND)
        self.assertEqual(await client.brands.get_by_code("0012"), BRAND)
        await client.brands.get_by_code("a/b ?#")
        self.assertEqual(
            [r.url.raw_path for r in self.requests[1:]],
            [
                b"/store/api/v2/brands?offset=0&limit=100",
                b"/store/api/v2/brands/7?identificador=id",
                b"/store/api/v2/brands/0012?identificador=codigo",
                b"/store/api/v2/brands/a%2Fb%20%3F%23?identificador=codigo",
            ],
        )
        self.assertTrue(all(req.url.host == "example.org" for req in self.requests))

    async def test_validate_before_auth(self):
        brands = self.client().brands
        for offset, limit in [(-1, 2), (1, 101), (0, 0), (True, 1), (0, 1.2)]:
            with self.assertRaises(ValueError):
                await brands.list(offset, limit)
        for code in ("", ".", "..", 12):
            with self.assertRaises(ValueError):
                await brands.get_by_code(code)
        with self.assertRaises(ValueError):
            await brands.get_by_id(False)
        self.assertFalse(self.requests)

    async def test_not_found_only_for_lookup(self):
        client = self.client(
            auth(),
            httpx.Response(404, headers={"Request-Id": "r1"}),
            httpx.Response(404, headers={"Request-Id": "r2"}),
        )
        with self.assertRaises(BrandNotFoundError) as lookup:
            await client.brands.get_by_code("bad")
        with self.assertRaises(APIError) as page:
            await client.brands.list()
        for error, operation, request_id in (
            (lookup.exception, "brands.lookup", "r1"),
            (page.exception, "brands.list", "r2"),
        ):
            self.assertEqual(
                (error.operation, error.status, error.request_id), (operation, 404, request_id)
            )

    async def test_lookup_timeout(self):
        async def handler(request):
            if request.url.path.endswith("/auth"):
                return auth()
            raise httpx.ReadTimeout("timeout")

        with self.assertRaises(RequestTimeoutError) as ctx:
            await self.client(handler=handler).brands.get_by_id(7)
        error = ctx.exception
        self.assertEqual(
            (error.operation, error.status, error.request_id), ("brands.lookup", None, None)
        )

    async def test_invalid_shapes(self):
        client = self.client(auth(), ok([]), ok({"marcas": []}))
        with self.assertRaises(InvalidResponseError) as ctx:
            await client.brands.get_by_id(1)
        self.assertEqual(ctx.exception.operation, "brands.lookup")
        with self.assertRaises(InvalidResponseError):
            await client.brands.list()

    async def test_optional_fields_and_extensions(self):
        brand = {**BRAND, "canaisVenda": {"principal": 3}, "novoCampo": "extra"}
        page = {"marcas": [brand], "info": {**PAGE["info"], "filtros": {"ativo": True}}}
        client = self.client(auth(), ok(page), ok(brand))
        result = await client.brands.list()
        self.assertEqual(result, page)
        self.assertEqual(result["marcas"][0], await client.brands.get_by_id(7))

    async def test_invalid_item_preserves_request_id(self):
        response = httpx.Response(
            200, json={**PAGE, "marcas": [None]}, headers={"Request-Id": "r2"}
        )
        client = self.client(auth(), response)
        with self.assertRaises(InvalidResponseError) as ctx:
            await client.brands.list()
        error = ctx.exception
        self.assertEqual(
            (error.operation, error.status, error.request_id), ("brands.list", 200, "r2")
        )
