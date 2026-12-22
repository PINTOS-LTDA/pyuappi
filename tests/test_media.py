import json

import httpx

from pyuappi import APIError, InvalidResponseError, RateLimitError
from tests.helpers import Case, auth, ok

ROOT = b"/store/api/v2/media/products"
IMAGE = {"tipo": "imagem", "url": "https://example.org/a.jpg", "idAtributoSimples": 0}
ENCODED = {"tipo": "imagem", "arquivoCodificado": "YWJj", "label": "Frente"}
CHANGE = {"id": 7, "ordem": 1, "label": "Frente", "idAtributoSimples": 0}
RESULT = [{**CHANGE, "idProduto": 12, "url": IMAGE["url"], "arquivo": "a.jpg", "extra": True}]


class MediaTests(Case):
    async def test_writes_and_quotas(self):
        media = self.client(
            auth(),
            ok(RESULT),
            ok(RESULT),
            ok(RESULT),
            ok(RESULT),
            httpx.Response(204),
            httpx.Response(204),
        ).media
        images = [IMAGE, ENCODED]
        self.assertEqual(await media.create("0012", images), RESULT)
        await media.create(12, [IMAGE] * 10)
        self.assertEqual(await media.update(12, [CHANGE]), RESULT)
        await media.update("A/B?#", [CHANGE] * 5)
        self.assertIsNone(await media.delete([7, 8]))
        await media.delete([9])
        self.assertEqual(self.times[1:], [0, 6, 6, 6.5, 6.5, 7])
        self.assertEqual(
            [(r.method, r.url.raw_path, json.loads(r.content)) for r in self.requests[1:]],
            [
                ("POST", ROOT + b"/0012?identificador=sku", {"midias": images}),
                ("POST", ROOT + b"/12?identificador=id", {"midias": [IMAGE] * 10}),
                ("PUT", ROOT + b"/12?identificador=id", {"midias": [CHANGE]}),
                ("PUT", ROOT + b"/A%2FB%3F%23?identificador=sku", {"midias": [CHANGE] * 5}),
                ("DELETE", ROOT, {"midias": [7, 8]}),
                ("DELETE", ROOT, {"midias": [9]}),
            ],
        )

    async def test_auth_cannot_change_validated_items(self):
        for action, original in (("create", IMAGE), ("update", CHANGE)):
            item = original.copy()

            async def handler(request):
                if request.url.path.endswith("/auth"):
                    item.update(id=9, url="bad")
                    return auth()
                return ok(RESULT)

            with self.subTest(action=action):
                media = self.client(handler=handler).media
                await getattr(media, action)(12, [item])
                self.assertEqual(json.loads(self.requests[-1].content), {"midias": [original]})

    async def test_empty_iterators_before_auth(self):
        media = self.client().media
        for method in (media.create, media.update):
            with self.subTest(method=method), self.assertRaises(ValueError):
                await method(12, iter([]))
        self.assertEqual(self.requests, [])

    async def test_image_hosts(self):
        media = self.client(auth(), ok(RESULT)).media
        for host in ("exa|mple.org", "%ZZ", "-example.org", "a..org", "a_.org"):
            with self.subTest(host=host), self.assertRaises(ValueError):
                await media.create(12, [{**IMAGE, "url": f"https://{host}/a"}])
        self.assertEqual(self.requests, [])
        hosts = ("cdn-1.example.org", "loja.exemplo.com.br", "café.org", "[2001:db8::1]:8080")
        images = [{**IMAGE, "url": f"https://{host}/a?q=1"} for host in hosts]
        await media.create(12, images)
        self.assertEqual(json.loads(self.requests[-1].content), {"midias": images})

    async def test_invalid_inputs_before_auth(self):
        media = self.client().media
        for target in (True, 0, -1, "", " ", ".", ".."):
            with self.assertRaises(ValueError):
                await media.create(target, [IMAGE])
            with self.assertRaises(ValueError):
                await media.update(target, [CHANGE])
        for batch in ([], "1", b"1"):
            with self.assertRaises(ValueError):
                await media.create(1, batch)
            with self.assertRaises(ValueError):
                await media.update(1, batch)
            with self.assertRaises(ValueError):
                await media.delete(batch)
        with self.assertRaises(ValueError):
            await media.create(1, [IMAGE] * 11)
        with self.assertRaises(ValueError):
            await media.update(1, [CHANGE] * 6)
        for item in (
            None,
            {"tipo": "imagem"},
            {**IMAGE, **ENCODED},
            {**IMAGE, "tipo": "video"},
            {**IMAGE, "idAtributoSimples": False},
            {**ENCODED, "arquivoCodificado": ""},
            {**ENCODED, "arquivoCodificado": "!!!"},
            *(
                {**IMAGE, "url": url}
                for url in ("", "ftp://host", "https:///a", "https://a b", "https://a:bad")
            ),
        ):
            with self.subTest(item=item), self.assertRaises(ValueError):
                await media.create(1, [IMAGE, item])
        for change in (
            {},
            {**CHANGE, "url": IMAGE["url"]},
            {**CHANGE, "arquivoCodificado": ENCODED["arquivoCodificado"]},
            {**CHANGE, "idAtributoSimples": -1},
        ):
            with self.assertRaises(ValueError):
                await media.update(1, [change])
        for value in (0, -1, True, "7"):
            with self.assertRaises(ValueError):
                await media.update(1, [{"id": value}])
            with self.assertRaises(ValueError):
                await media.delete([7, value])
        for ids in ({7: "label"}, bytearray(b"7"), memoryview(b"7")):
            with self.assertRaises(ValueError):
                await media.delete(ids)
        self.assertEqual(self.requests, [])

    async def test_errors(self):
        media = self.client(
            auth(),
            httpx.Response(200, content=b"private"),
            ok({"midias": []}),
            httpx.Response(200, json=[{}, None], headers={"Request-Id": "abc"}),
            httpx.Response(201, json=RESULT),
            httpx.Response(404),
            ok([]),
        ).media
        for request_id in (None, None, "abc"):
            with self.assertRaises(InvalidResponseError) as caught:
                await media.create(12, [IMAGE])
            error = caught.exception
            self.assertEqual(
                (error.operation, error.status, error.request_id), ("media.create", 200, request_id)
            )
            self.assertNotIn("private", str(error))
        with self.assertRaises(InvalidResponseError):
            await media.update(12, [CHANGE])
        with self.assertRaises(APIError):
            await media.delete([7])
        with self.assertRaises(InvalidResponseError):
            await media.delete([7])

    async def test_quota_exceeds_deadline(self):
        media = self.client(auth(), ok(RESULT), timeout=5).media
        await media.create(12, [IMAGE])
        with self.assertRaises(RateLimitError) as caught:
            await media.create("0012", [IMAGE])
        self.assertEqual(caught.exception.retry_after, 6)
        self.assertEqual(len(self.requests), 2)
