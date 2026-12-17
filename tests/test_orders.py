import json

import httpx

from pyuappi import APIError, InvalidResponseError, RateLimitError, RequestTimeoutError
from pyuappi.infrastructure._limits import Limits
from pyuappi.infrastructure.routes import ORDER_ROUTES
from tests.helpers import Case, auth, ok

ORDER = {"numeroPedido": "001-2", "detalhes": {"numeroPedidoBase": "001"}, "extra": True}
PAGE = {"pedidos": [ORDER], "info": {"total": 1}}
QUEUE = {**PAGE, "identificadoresFila": ["001-2"]}
BLOCKED = {
    "id": 1,
    "numeroPedido": "001",
    "emailCliente": "a@example.org",
    "dataEmissao": "2025-01-01 12:00:00",
    "valorTotal": 10,
    "bloqueios": [{"id": 1}],
}
HISTORY = {
    "id": "2",
    "idPedidoItem": "003",
    "idSubpedido": 4,
    "numeroPedido": "001",
    "numeroSubpedido": "001-2",
    "dataAlteracao": "2025-01-02 12:00:00",
    "historicoAlteracoes": [{"tipo": "remocao"}],
}
STATUS = {"status": 7, "email": False, "sms": False}


class OrdersTests(Case):
    def check(self, method, suffix="", params=None, body=None):
        request = self.requests[-1]
        self.assertEqual(request.method, method)
        self.assertEqual(
            request.url.raw_path.split(b"?")[0], ("/store/api/v2/orders" + suffix).encode()
        )
        self.assertEqual(dict(request.url.params), params or {})
        self.assertEqual(json.loads(request.content) if request.content else None, body)
        self.assertEqual(request.headers["Authorization"], "Bearer first")

    async def test_queries(self):
        tx = {"numeroPedido": "001-2", "transacoes": [{"id": 1}]}
        orders = self.client(auth(), ok(PAGE), ok(ORDER), ok(tx)).orders
        self.assertEqual(
            await orders.list(
                2,
                5,
                status=[1, 2, 3],
                origem=["api", "connect"],
                dataEmissao=["2025-01-01", "2025-01-31"],
                idMarketplaceSeller=0,
                assinatura=False,
                codigoArmazem=["01", "02"],
                idArmazem=[3, 4],
                idAssinatura=[4, 5],
            ),
            PAGE,
        )
        self.check(
            "GET",
            params={
                "offset": "2",
                "limit": "5",
                "status": "1|2|3",
                "origem": "api|connect",
                "dataEmissao": "2025-01-01|2025-01-31",
                "idMarketplaceSeller": "0",
                "assinatura": "false",
                "codigoArmazem": "01|02",
                "idArmazem": "3|4",
                "idAssinatura": "4|5",
            },
        )
        self.assertEqual(await orders.get("A/B #"), ORDER)
        self.check("GET", "/A%2FB%20%23")
        self.assertEqual(await orders.transactions("001-2"), tx)
        self.check("GET", "/001-2/payments/transactions")

    async def test_queue_and_explicit_ack(self):
        orders = self.client(auth(), ok(QUEUE), httpx.Response(204), httpx.Response(204)).orders
        self.assertEqual(
            await orders.queue(5, possuiServico=True, idArmazem=[1, 2], codigoArmazem=["01", "02"]),
            QUEUE,
        )
        self.check(
            "GET",
            "/queue",
            {"limit": "5", "possuiServico": "true", "idArmazem": "1|2", "codigoArmazem": "01|02"},
        )
        self.assertEqual(len(self.requests), 2)
        self.assertIsNone(await orders.ack("001-2"))
        self.check("DELETE", "/queue/001-2")
        self.assertIsNone(await orders.ack_many(["001", "001-2"]))
        self.check("DELETE", "/queue", body={"pedidos": ["001", "001-2"]})

    async def test_create_and_update(self):
        orders = self.client(
            auth(), httpx.Response(201, json=ORDER), *(httpx.Response(204) for _ in range(3))
        ).orders
        data = {
            "idPedidoCanal": 1,
            "prefixoPedido": "ABC",
            "idStatus": 1,
            "parceiroCanal": "erp",
            "dataEmissao": "2025-01-01 12:00:00",
            "cliente": {},
            "entrega": {},
            "valores": {"frete": 0},
            "itens": [
                {"sku": "01", "quantidade": 1, "nome": "Item", "tipo": "padrao", "valor": 10}
            ],
            "pagamento": {},
        }
        with self.assertRaises(ValueError):
            await orders.create({**data, "valores": {"frete": -1}})
        self.assertEqual(await orders.create(data), ORDER)
        self.check("POST", body=data)
        self.assertIsNone(await orders.update_status("001-2", STATUS))
        self.check("PUT", "/001-2/status", body=STATUS)
        sale = {
            "idCanalVenda": 0,
            "vendaInterna": {"idUsuario": 1, "enviarEmail": False},
            "cliente": {},
            "entrega": {"valorFrete": 0},
            "itens": [{"idProduto": 1, "idAtributoValor": 0, "quantidade": 1}],
        }
        with self.assertRaises(ValueError):
            await orders.create_internal_sale(
                {**sale, "itens": [{"idProduto": 1, "quantidade": 0}]}
            )
        self.assertIsNone(await orders.create_internal_sale(sale))
        self.check("POST", "/internal-sale", body=sale)
        info = [{"hash": "origem", "valor": "site"}]
        self.assertIsNone(await orders.update_more_info("001-2", info))
        self.check("PUT", "/001-2/more-info", body={"informacoesAdicionais": info})

    async def test_blocking(self):
        page = {"pedidos": [BLOCKED], "info": {}}
        orders = self.client(auth(), ok(page), httpx.Response(200)).orders
        self.assertEqual(
            await orders.blocking(status="pendente", usuario="01", identificador="codigo"), page
        )
        self.check(
            "GET",
            "/blocking",
            {
                "offset": "0",
                "limit": "100",
                "status": "pendente",
                "usuario": "01",
                "identificador": "codigo",
            },
        )
        updates = [{"idBloqueio": 1, "status": "pendente", "situacaoBloqueio": "analise"}]
        self.assertIsNone(await orders.update_blocking_status("a@example.org", updates))
        self.check(
            "PUT",
            "/blocking/status",
            body={"usuario": {"email": "a@example.org"}, "bloqueios": updates},
        )

    async def test_composition(self):
        orders = self.client(auth(), ok(HISTORY), ok({"id": 5}), httpx.Response(204)).orders
        self.assertEqual(await orders.get_composition_change(2), HISTORY)
        self.check("GET", "/change-composition/2")
        updates = [{"idPedidoItem": 3, "alteracao": {"quantidade": 1, "valorFrete": 0}}]
        self.assertEqual(await orders.update_composition(updates), {"id": 5})
        self.check("PUT", "/change-composition-batch", body={"composicao": updates})
        self.assertIsNone(await orders.remove_composition([3, 4]))
        self.check("DELETE", "/change-composition-batch", body={"composicao": [3, 4]})

    async def test_validation_before_auth(self):
        o = self.client().orders
        for call in (
            o.get("queue"),
            o.get("blocking"),
            o.get(".."),
            o.get(1),
            o.ack(""),
            o.update_status("blocking", STATUS),
            o.update_status("1", {"status": 1}),
            o.list(-1),
            o.list(origem="invalid"),
            o.blocking(status="reprovado"),
            o.list(limit=101),
            o.list(status=[]),
            o.list(possuiServico=True),
            o.queue(offset=0),
            o.queue(limit=0),
            o.queue(origem="api"),
            o.queue(assinatura="false"),
            o.blocking(limit=True),
            o.blocking(status=["pendente", "aprovado"]),
            o.list(origem=["api", "connect", "wapstore"]),
            o.list(dataEmissao="1|2|3"),
            o.list(idArmazem=[1, 2, 3]),
            o.list(codigoArmazem=["a", "b", "c"]),
            o.queue(idArmazem=[1, 2, 3]),
            o.queue(codigoArmazem=["a", "b", "c"]),
            o.ack_many("001"),
            o.ack_many([]),
            o.create({}),
            o.create_internal_sale({}),
            o.update_more_info("1", []),
            o.get_composition_change(False),
            o.update_blocking_status("a@example.org", [{"idBloqueio": 1, "status": "pendente"}]),
            o.remove_composition([0]),
            o.update_composition([]),
            *(
                o.update_composition([{"idPedidoItem": 1, "alteracao": change}])
                for change in (
                    {},
                    {"quantidade": 0},
                    {"valorFrete": -1},
                    {"valorFrete": float("nan")},
                )
            ),
        ):
            with self.subTest(call=call), self.assertRaises(ValueError):
                await call
        self.assertEqual(self.requests, [])

    async def test_queue_ack_only_persisted_numbers_in_queue(self):
        for orders, expected in (([], []), ([ORDER, {"numeroPedido": "002"}], ["001-2"])):
            with self.subTest(orders=orders):
                page = {
                    "pedidos": orders,
                    "info": {},
                    "identificadoresFila": ["001-2", "003"],
                    "pedidosComErro": ["003"],
                }
                client = self.client(auth(), ok(page), httpx.Response(204))
                fila = await client.orders.queue(limit=20)
                persisted = {order["numeroPedido"] for order in fila["pedidos"]}
                numbers = [n for n in fila["identificadoresFila"] if n in persisted]
                if numbers:
                    await client.orders.ack_many(numbers)
                if expected:
                    self.check("DELETE", "/queue", body={"pedidos": expected})
                else:
                    self.check("GET", "/queue", {"limit": "20"})

    async def test_required_order_numbers(self):
        for bad in ({}, {"numeroPedido": ""}, {"numeroPedido": "  "}, {"numeroPedido": 1}):
            for method in ("list", "queue", "transactions"):
                with self.subTest(method=method, bad=bad), self.assertRaises(InvalidResponseError):
                    if method == "transactions":
                        await self.client(
                            auth(), ok({**bad, "transacoes": []})
                        ).orders.transactions("001")
                    else:
                        page = {**QUEUE, "pedidos": [ORDER, bad]}
                        await getattr(self.client(auth(), ok(page)).orders, method)()

    async def test_blocked_order_fields(self):
        for key in BLOCKED:
            incomplete = BLOCKED.copy()
            del incomplete[key]
            with self.subTest(missing=key), self.assertRaises(InvalidResponseError):
                page = {"pedidos": [BLOCKED, incomplete], "info": {}}
                await self.client(auth(), ok(page)).orders.blocking()
        for key, value in (
            ("id", True),
            ("numeroPedido", " "),
            ("numeroPedido", 1),
            ("numeroPedido", ""),
            ("emailCliente", None),
            ("dataEmissao", 1),
            ("valorTotal", False),
            ("bloqueios", {}),
            ("bloqueios", [1]),
        ):
            with self.subTest(key=key, value=value), self.assertRaises(InvalidResponseError):
                page = {"pedidos": [{**BLOCKED, key: value}], "info": {}}
                await self.client(auth(), ok(page)).orders.blocking()

    async def test_composition_change_fields(self):
        for key in HISTORY:
            incomplete = HISTORY.copy()
            del incomplete[key]
            with self.subTest(missing=key), self.assertRaises(InvalidResponseError):
                await self.client(auth(), ok(incomplete)).orders.get_composition_change(2)
        for key, value in (
            ("id", True),
            ("idPedidoItem", ""),
            ("idSubpedido", None),
            ("numeroPedido", 1),
            ("numeroSubpedido", " "),
            ("dataAlteracao", None),
            ("historicoAlteracoes", [1]),
        ):
            with self.subTest(key=key, value=value), self.assertRaises(InvalidResponseError):
                await self.client(
                    auth(), ok({**HISTORY, key: value})
                ).orders.get_composition_change(2)

    async def test_invalid_responses(self):
        for method, args, bad in (
            ("get", ("001",), [{}, {"numeroPedido": 1}]),
            ("list", (), [{"pedidos": []}, {"pedidos": [1], "info": {}}]),
            ("queue", (), [PAGE, {**QUEUE, "identificadoresFila": [1]}]),
            ("transactions", ("001",), [{}, {"transacoes": [1]}]),
            ("get_composition_change", (1,), [{}, {"historicoAlteracoes": {}}]),
            (
                "update_composition",
                ([{"idPedidoItem": 1, "alteracao": {"quantidade": 1}}],),
                [{}, {"id": True}],
            ),
        ):
            for response in [httpx.Response(200), *map(ok, bad)]:
                with self.subTest(method=method), self.assertRaises(InvalidResponseError):
                    await getattr(self.client(auth(), response).orders, method)(*args)

    async def test_errors(self):
        for code, error in [(404, APIError), (429, RateLimitError), (201, InvalidResponseError)]:
            with self.assertRaises(error) as caught:
                await self.client(
                    auth(), httpx.Response(code, text="private"), timeout=1
                ).orders.get("private")
            self.assertNotIn("private", str(caught.exception))
            self.assertEqual(caught.exception.operation, "orders.get")

        async def timeout(request):
            if request.url.path.endswith("/auth"):
                return auth()
            raise httpx.ReadTimeout("private")

        with self.assertRaises(RequestTimeoutError):
            await self.client(handler=timeout).orders.ack("001")

    def test_quotas(self):
        special = {
            "list": 120,
            "queue": 120,
            "blocking": 120,
            "update_blocking_status": 120,
            "ack": 12000,
            "ack_many": 1000,
        }
        self.assertEqual(len(ORDER_ROUTES), 15)
        for operation in ORDER_ROUTES:
            self.assertEqual(
                Limits.intervals[operation], 60 / special.get(operation.removeprefix("orders."), 60)
            )
