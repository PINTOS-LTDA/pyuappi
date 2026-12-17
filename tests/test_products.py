import json

import httpx

from pyuappi import APIError, InvalidResponseError, ProductNotFoundError, TransportError
from pyuappi.infrastructure._limits import Limits
from pyuappi.infrastructure.routes import PRODUCT_ROUTES
from tests.helpers import Case, auth, ok

PRODUCT = {"id": 7, "sku": "0012", "nome": "Teste", "estoque": 5}
PAGE = {"produtos": [PRODUCT], "info": {"total": 1, "filtros": []}}


class ProductsTests(Case):
    def check(self, method, path, params=None, body=None):
        req = self.requests[-1]
        self.assertEqual(req.method, method)
        self.assertEqual(req.url.raw_path.split(b"?")[0], ("/store/api/v2/" + path).encode())
        self.assertEqual(dict(req.url.params), params or {})
        self.assertEqual(json.loads(req.content) if req.content else None, body)
        self.assertIn("Bearer", req.headers["Authorization"])

    async def test_catalog_queries_and_separate_brand_budget(self):
        attrs = {"atributos": [], "info": {}}
        client = self.client(auth(), ok(PAGE), ok(PRODUCT), ok(PRODUCT), ok(attrs), ok(), ok(PAGE))
        products = client.products
        self.assertEqual(await products.list(0, 2, sku=["A", "0012"]), PAGE)
        self.check("GET", "products", {"sku": "A|0012", "offset": "0", "limit": "2"})
        self.assertEqual(await products.get_by_id(7), PRODUCT)
        self.check("GET", "products/7", {"identificador": "id"})
        self.assertEqual(await products.get_by_sku("0012"), PRODUCT)
        self.check("GET", "products/0012", {"identificador": "sku"})
        self.assertEqual(await products.attributes("A/B #", 1, 100), attrs)
        self.check(
            "GET",
            "products/A%2FB%20%23/attributes",
            {"identificador": "sku", "offset": "1", "limit": "100"},
        )
        await client.brands.get_by_id(7)
        await products.list()
        self.assertEqual(self.times, [0, 0, 0, 1, 1, 1, 1])

    async def test_create_and_update(self):
        products = self.client(auth(), *(ok(PRODUCT) for _ in range(6))).products
        for suffix, resource in (
            ("", "products"),
            ("_list", "products-list"),
            ("_bundle", "products-conjunct"),
        ):
            with self.subTest(resource=resource):
                data = {"sku": "0012", "ativo": False}
                self.assertEqual(await getattr(products, "create" + suffix)(data), PRODUCT)
                self.check("POST", resource, body=data)
                identifier = 7 if suffix else "0012"
                self.assertEqual(
                    await getattr(products, "update" + suffix)(identifier, data), PRODUCT
                )
                self.check(
                    "PUT",
                    f"{resource}/{identifier}",
                    {} if suffix else {"identificador": "sku"},
                    data,
                )
        self.assertEqual(self.times, [0] * 7)

    async def test_hierarchy(self):
        attrs = [{"idAtributoUnico": 1, "sku": "ab"}]
        data = {"hierarquiaProdutos": [PRODUCT]}
        products = self.client(auth(), ok(data)).products
        self.assertEqual(await products.update_hierarchy(1, attrs), data)
        self.check(
            "PUT", "products/attributes-hierarchy/1", {"identificador": "id"}, {"atributos": attrs}
        )

    async def test_batch_routes(self):
        indication = {"idProduto": 1, "idsProdutosIndicados": [2]}
        pair = {
            "idProduto": 1,
            "produtosCompreJunto": [
                {"idProdutoIndicado": 2, "tipoValor": "valor", "valorDesconto": 5}
            ],
        }
        cases = [
            ("update_stock", "PUT", "stock", "estoques", {"sku": "A", "estoque": 0}),
            ("update_prices", "PUT", "price", "precos", {"sku": "A", "precoPor": 2.5}),
            ("assign_channels", "POST", "sales-channel", "canais", {"sku": "A", "idCanalVenda": 2}),
            ("add_indications", "POST", "indications", "indicacoes", indication),
            ("remove_indications", "DELETE", "indications", "indicacoes", indication),
            ("create_pair_offers", "POST", "pair-offers", "compreJunto", pair),
            ("update_pair_offers", "PUT", "pair-offers", "compreJunto", pair),
            ("remove_pair_offers", "DELETE", "pair-offers", "compreJunto", indication),
        ]
        products = self.client(
            auth(), *(httpx.Response(201, json={"id": 8}) for _ in cases)
        ).products
        for name, method, suffix, key, item in cases:
            with self.subTest(name=name):
                self.assertEqual(await getattr(products, name)([item]), {"id": 8})
                self.check(method, "products/" + suffix + "-batch", body={key: [item]})
        self.assertEqual(self.now, 0)

    async def test_reserve_variants(self):
        for key in ("pedidos", "reservas"):
            page = {key: [{"id": 8}], "info": {}}
            products = self.client(auth(), ok(page), ok({"id": 8})).products
            self.assertEqual(await products.reserves(status="ativo", origem="omni|wapstore"), page)
            self.check(
                "GET",
                "products/reserves",
                {
                    "offset": "0",
                    "limit": "100",
                    "status": "ativo",
                    "origem": "omni|wapstore",
                },
            )
            self.assertEqual(await products.get_reserve(8), {"id": 8})
            self.check("GET", "products/reserves/8")

    async def test_queues_and_explicit_acknowledgements(self):
        alerts = {"alertas": [], "info": {}}
        products = self.client(
            auth(),
            ok({**PAGE, "identificadoresFila": [7]}),
            httpx.Response(204),
            httpx.Response(204),
            ok(alerts),
            ok({**alerts, "identificadoresFila": ["4"]}),
            httpx.Response(204),
        ).products
        queue = await products.queue(
            3, data_atualizacao="2026-10-01", servico=False, id_armazem=3, id_atributo=5
        )
        self.check(
            "GET",
            "products/queue",
            {
                "limit": "3",
                "dataAtualizacao": "2026-10-01",
                "servico": "false",
                "idArmazem": "3",
                "idAtributo": "5",
            },
        )
        self.assertIsNone(await products.ack("0012"))
        self.check("DELETE", "products/queue/0012", {"identificador": "sku"})
        self.assertIsNone(await products.ack_many(queue["identificadoresFila"]))
        self.check("DELETE", "products/queue", {"identificador": "id"}, {"produtos": [7]})
        self.assertEqual(await products.stock_alerts(), alerts)
        self.check("GET", "products/stock-alerts", {"offset": "0", "limit": "100"})
        waiting = await products.stock_alert_queue()
        self.check("GET", "products/stock-alerts/queue", {"limit": "100"})
        self.assertIsNone(await products.ack_stock_alert(waiting["identificadoresFila"][0]))
        self.check("DELETE", "products/stock-alerts/queue/4")

    def test_limits(self):
        special = {
            "list": 120,
            "attributes": 10000,
            "reserves": 120,
            "queue": 120,
            "ack": 12000,
            "ack_many": 1000,
            "stock_alerts": 240,
            "ack_stock_alert": 12000,
        }
        self.assertEqual(len(PRODUCT_ROUTES), 26)
        for key in PRODUCT_ROUTES:
            self.assertEqual(Limits.intervals[key], 60 / special.get(key.split(".")[1], 60))

    async def test_replay_preserves_body_and_quota(self):
        products = self.client(
            auth(),
            httpx.Response(401),
            auth("second"),
            httpx.Response(429, headers={"Retry-After": "3"}),
            ok(PRODUCT),
        ).products
        await products.update(7, {"ativo": False})
        attempts = [r for r in self.requests if r.method == "PUT"]
        self.assertEqual([json.loads(r.content) for r in attempts], [{"ativo": False}] * 3)
        self.assertEqual(self.times, [0, 0, 2, 2, 5])

    async def test_no_retry_on_ambiguous_write(self):
        async def handler(req):
            if req.url.path.endswith("/auth"):
                return auth()
            raise httpx.ReadError("connection lost")

        products = self.client(handler=handler).products
        with self.assertRaises(TransportError):
            await products.create({"sku": "a"})
        self.assertEqual(len(self.requests), 2)
        products = self.client(auth(), httpx.Response(500)).products
        with self.assertRaises(APIError):
            await products.create({"sku": "b"})
        self.assertEqual(len(self.requests), 4)

    async def test_bad_responses(self):
        products = self.client(
            auth(),
            httpx.Response(404),
            ok(PAGE),
            ok({"id": 1}),
            httpx.Response(201, json={"id": "bad"}),
        ).products
        with self.assertRaises(ProductNotFoundError):
            await products.get_by_sku("missing")
        with self.assertRaises(InvalidResponseError):
            await products.queue()
        for _ in range(2):
            with self.assertRaises(InvalidResponseError):
                await products.update_stock([{"sku": "a", "estoque": 1}])

    async def test_invalid_input_before_sign_in(self):
        products = self.client().products
        for call in (
            products.list(limit=101),
            products.attributes(".."),
            products.queue(0),
            products.get_by_id(True),
            products.get_by_sku(""),
            products.update_list("1", {"sku": "X"}),
            products.ack_many([7, "0012"]),
            products.ack_many([]),
            products.ack_many("ab"),
            products.update_prices([]),
            products.ack_stock_alert("a"),
            products.update(1, {}),
        ):
            with self.assertRaises(ValueError):
                await call
        self.assertFalse(self.requests)
