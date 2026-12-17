import asyncio
import unittest

import httpx

from pyuappi import Brand, BrandPage, UappiClient
from pyuappi.infrastructure._limits import Limits

PAGE: BrandPage = {
    "marcas": [],
    "info": {
        "prev": "",
        "self": "https://example.org/api/v2/brands",
        "next": "",
        "offset": 0,
        "limit": 100,
        "exibindo": 0,
        "total": 0,
    },
}
BRAND: Brand = {
    "id": 7,
    "codigo": "0012",
    "nome": "Marca local",
    "titulo": "Catálogo",
    "descricao": "Resumo",
    "descricaoLonga": "Detalhes",
    "titleSocial": "Marca",
    "descricaoSocial": "Catálogo da marca",
    "urlImagemOpenGraph": "",
    "urlImagemTwitter": "",
    "linkCanonical": "https://example.org/marca",
    "googleDescription": "Descrição",
    "logo": "https://example.org/logo.png",
    "ativo": True,
    "dataCadastro": "2020-01-10 01:02:04",
}


def auth(token="first"):
    return httpx.Response(201, json={"token": token})


def ok(data=BRAND):
    return httpx.Response(200, json=data)


class Case(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.now = 0.0
        self.requests = []
        self.times = []

    def client(self, *responses, handler=None, **kwargs):
        script = iter(responses)

        async def sleep(delay):
            self.now += delay
            await asyncio.sleep(0)

        async def mock(request):
            self.requests.append(request)
            self.times.append(self.now)
            if handler:
                return await handler(request)
            return next(script)

        client = UappiClient(
            base_url="https://example.org/store/api",
            api_key="private-key",
            secret_key="private-secret",
            transport=httpx.MockTransport(mock),
            **kwargs,
        )
        client._session._limits = Limits(lambda: self.now, sleep)
        self.addAsyncCleanup(client.aclose)
        return client
