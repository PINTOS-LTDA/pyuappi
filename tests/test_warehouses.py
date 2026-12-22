import json

import httpx

from pyuappi import APIError, InvalidResponseError, RequestTimeoutError, WarehouseNotFoundError
from pyuappi.infrastructure.routes import WAREHOUSE_ROUTES
from tests.helpers import PAGE, Case, auth, ok

DATA = {
    "codigo": "0001",
    "razaoSocial": "Loja Exemplo",
    "nomeFantasia": "Centro",
    "cnpj": "12ABC345000190",
    "cep": "01001000",
    "endereco": "Praça da Sé",
    "numero": "10",
    "bairro": "Sé",
    "email": "loja@example.org",
}
WAREHOUSE = {**DATA, "id": 7, "cnaesBloqueados": ["4322302"], "numeroTabela": "0"}
ROOT = b"/store/api/v2/warehouses"


class WarehousesTests(Case):
    async def test_reads(self):
        empty = {"armazens": [], "info": PAGE["info"]}
        page = {"armazens": [WAREHOUSE], "info": {**PAGE["info"], "exibindo": 1}}
        item = {**WAREHOUSE, "cnaesBloqueados": [4322302]}
        warehouses = self.client(auth(), ok(empty), ok(page), ok(item)).warehouses
        self.assertEqual(await warehouses.list(), empty)
        self.assertEqual(await warehouses.list(2, 1, codigo="0001|CD-02"), page)
        self.assertEqual(await warehouses.get_by_id(7), item)
        self.assertEqual(
            [(r.method, r.url.raw_path) for r in self.requests[1:]],
            [
                ("GET", ROOT + b"?offset=0&limit=100"),
                ("GET", ROOT + b"?offset=2&limit=1&codigo=0001%7CCD-02"),
                ("GET", ROOT + b"/7"),
            ],
        )

    async def test_create(self):
        full = {
            **DATA,
            "codigo": "0" * 50,
            "nomeFantasia": "A" * 250,
            "principal": False,
            "numeroTabela": 0,
            "cnaesBloqueados": [4322302],
            "celular": "(11) 99999-9999",
        }
        warehouses = self.client(
            auth(), httpx.Response(201, json=WAREHOUSE), httpx.Response(201, json=WAREHOUSE)
        ).warehouses
        for data in (DATA, full):
            expected = data.copy()
            self.assertEqual(await warehouses.create(data), WAREHOUSE)
            request = self.requests[-1]
            self.assertEqual((request.method, request.url.raw_path), ("POST", ROOT))
            self.assertEqual(json.loads(request.content), expected)

    async def test_validate_before_auth(self):
        warehouses = self.client().warehouses
        for offset, limit in [(-1, 1), (0, 0), (0, 101), (True, 1)]:
            with self.assertRaises(ValueError):
                await warehouses.list(offset, limit)
        for code in ("", " |001", "001|", "1||2", 1):
            with self.assertRaises(ValueError):
                await warehouses.list(codigo=code)
        for identifier in (True, 0, -1, "7"):
            with self.assertRaises(ValueError):
                await warehouses.get_by_id(identifier)
        for key in DATA:
            with self.subTest(missing=key), self.assertRaises(ValueError):
                await warehouses.create({k: v for k, v in DATA.items() if k != key})
        for key, value in (
            ("codigo", " "),
            ("numero", "0" * 51),
            ("bairro", "x" * 251),
            ("email", "x" * 101),
            ("cnpj", "12.34567890123"),
            ("cep", "1234567a"),
            ("celular", "1" * 16),
            ("telefone", "1" * 51),
            ("observacao", None),
            ("numeroTabela", "1"),
            ("idPais", True),
            ("principal", 1),
            ("cnaesBloqueados", ["4322302"]),
            ("cnaesBloqueados", [True]),
        ):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                await warehouses.create({**DATA, key: value})
        self.assertFalse(self.requests)

    async def test_errors(self):
        warehouses = self.client(
            auth(),
            httpx.Response(404),
            httpx.Response(404),
            ok({"armazens": [None], "info": PAGE["info"]}),
            ok([]),
            ok(WAREHOUSE),
            httpx.Response(201, json=[]),
        ).warehouses
        with self.assertRaises(WarehouseNotFoundError):
            await warehouses.get_by_id(7)
        with self.assertRaises(APIError):
            await warehouses.list()
        with self.assertRaises(InvalidResponseError):
            await warehouses.list()
        with self.assertRaises(InvalidResponseError):
            await warehouses.get_by_id(7)
        for _ in range(2):
            with self.assertRaises(InvalidResponseError):
                await warehouses.create(DATA)

    async def test_timeout(self):
        async def handler(request):
            if request.url.path.endswith("/auth"):
                return auth()
            raise httpx.ReadTimeout("timeout")

        with self.assertRaises(RequestTimeoutError) as error:
            await self.client(handler=handler).warehouses.list()
        self.assertEqual(error.exception.operation, "warehouses.list")

    def test_quotas(self):
        self.assertEqual(
            {key: route.rpm for key, route in WAREHOUSE_ROUTES.items()},
            {"warehouses.list": 240, "warehouses.lookup": 60, "warehouses.create": 60},
        )
