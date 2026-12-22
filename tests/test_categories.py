import json

import httpx

from pyuappi import APIError, CategoryNotFoundError, InvalidResponseError, RequestTimeoutError
from pyuappi.infrastructure.routes import CATEGORY_ROUTES
from tests.helpers import PAGE, Case, auth, ok

DATA = {
    "nome": "Calçados",
    "titulo": "Calçados",
    "descricao": "Sapatos",
    "descricaoLonga": "Sapatos e tênis",
    "ativo": False,
    "canaisVenda": [0, 54],
}
CATEGORY = {**DATA, "id": 7, "codigo": "001", "extra": True}
BATCH = {"categorias": [CATEGORY]}
ROOT = b"/store/api/v2/categories"


class CategoriesTests(Case):
    async def test_reads(self):
        empty = {"categorias": [], "info": PAGE["info"]}
        page = {**BATCH, "info": {**PAGE["info"], "total": 1, "exibindo": 1}}
        categories = self.client(auth(), ok(empty), ok(page), ok(CATEGORY), ok(CATEGORY)).categories
        self.assertEqual(await categories.list(), empty)
        self.assertEqual(await categories.list(2, 1), page)
        self.assertEqual(await categories.get_by_id(7), CATEGORY)
        self.assertEqual(await categories.get_by_code("001"), CATEGORY)
        self.assertEqual(
            [(r.method, r.url.raw_path) for r in self.requests[1:]],
            [
                ("GET", ROOT + b"?offset=0&limit=100"),
                ("GET", ROOT + b"?offset=2&limit=1"),
                ("GET", ROOT + b"/7?identificador=id"),
                ("GET", ROOT + b"/001?identificador=codigo"),
            ],
        )
        self.assertEqual(self.times[-1] - self.times[-2], 1)

    async def test_writes(self):
        categories = self.client(
            auth(),
            httpx.Response(201, json=CATEGORY),
            ok(CATEGORY),
            ok(CATEGORY),
            ok(BATCH),
            ok(BATCH),
        ).categories
        updates = [
            {"identificador": "id", "id": 7, "codigo": ""},
            {"identificador": "codigo", "codigo": "001", "ativo": False},
        ]
        self.assertEqual(await categories.create(DATA), CATEGORY)
        self.assertEqual(await categories.update(7, {"codigo": ""}), CATEGORY)
        self.assertEqual(await categories.update("a/b ?#", {"ativo": False}), CATEGORY)
        self.assertEqual(await categories.create_batch([DATA]), BATCH)
        self.assertEqual(await categories.update_batch(updates), BATCH)
        self.assertEqual(
            [(r.method, r.url.raw_path, json.loads(r.content)) for r in self.requests[1:]],
            [
                ("POST", ROOT, DATA),
                ("PUT", ROOT + b"/7?identificador=id", {"codigo": ""}),
                ("PUT", ROOT + b"/a%2Fb%20%3F%23?identificador=codigo", {"ativo": False}),
                ("POST", ROOT + b"/batch", {"categorias": [DATA]}),
                ("PUT", ROOT + b"/batch", {"categorias": updates}),
            ],
        )

    async def test_validate_before_auth(self):
        categories = self.client().categories
        for offset, limit in [(-1, 100), (0, 0), (0, 101), (False, 1)]:
            with self.assertRaises(ValueError):
                await categories.list(offset, limit)
        for value in (True, 0, -1, "001"):
            with self.assertRaises(ValueError):
                await categories.get_by_id(value)
        for value in ("", "  ", ".", "..", 1):
            with self.assertRaises(ValueError):
                await categories.get_by_code(value)
        for value in ("", ".", False, 0):
            with self.assertRaises(ValueError):
                await categories.update(value, {"ativo": True})
        for key in ("nome", "titulo", "descricao", "descricaoLonga", "ativo"):
            invalid = DATA.copy()
            del invalid[key]
            with self.assertRaises(ValueError):
                await categories.create(invalid)
            with self.assertRaises(ValueError):
                await categories.create_batch([DATA, invalid])
        for method in (categories.create_batch, categories.update_batch):
            for items in ([], "bad", [None]):
                with self.assertRaises(ValueError):
                    await method(items)
        for item in (
            {"id": 7},
            {"identificador": "sku", "codigo": "001"},
            {"identificador": "id", "codigo": "001"},
            {"identificador": "id", "id": True},
            {"identificador": "codigo", "id": 7},
            {"identificador": "codigo", "codigo": ""},
        ):
            with self.assertRaises(ValueError):
                await categories.update_batch([{"identificador": "id", "id": 7}, item])
        self.assertFalse(self.requests)

    async def test_not_found(self):
        categories = self.client(auth(), *(httpx.Response(404) for _ in range(3))).categories
        with self.assertRaises(CategoryNotFoundError):
            await categories.get_by_code("001")
        with self.assertRaises(APIError):
            await categories.update(7, {"ativo": False})
        with self.assertRaises(APIError):
            await categories.list()

    async def test_invalid_responses(self):
        categories = self.client(
            auth(),
            ok(CATEGORY),
            ok(BATCH),
            httpx.Response(200, content=b"{"),
            ok({"marcas": []}),
            httpx.Response(200, json={"categorias": [None]}, headers={"Request-Id": "abc"}),
        ).categories
        with self.assertRaises(InvalidResponseError):
            await categories.create(DATA)
        with self.assertRaises(InvalidResponseError):
            await categories.list()
        with self.assertRaises(InvalidResponseError):
            await categories.get_by_id(7)
        with self.assertRaises(InvalidResponseError):
            await categories.create_batch([DATA])
        with self.assertRaises(InvalidResponseError) as error:
            await categories.update_batch([{"identificador": "id", "id": 7, "ativo": False}])
        self.assertEqual(error.exception.request_id, "abc")
        self.assertEqual(len(self.requests), 6)

    async def test_timeout(self):
        async def handler(request):
            if request.url.path.endswith("/auth"):
                return auth()
            raise httpx.ReadTimeout("timeout")

        with self.assertRaises(RequestTimeoutError) as error:
            await self.client(handler=handler).categories.list()
        self.assertEqual(error.exception.operation, "categories.list")

    def test_quotas(self):
        self.assertEqual(
            {key: route.rpm for key, route in CATEGORY_ROUTES.items()},
            {
                "categories.list": 120,
                "categories.lookup": 60,
                "categories.create": 120,
                "categories.update": 120,
                "categories.create_batch": 120,
                "categories.update_batch": 120,
            },
        )
