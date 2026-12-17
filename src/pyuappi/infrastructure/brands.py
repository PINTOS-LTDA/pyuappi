from typing import cast

from ..brands.models import Brand, BrandPage
from .http import UappiHTTP
from .responses import json_collection, json_object


class UappiBrandReader:
    def __init__(self, session: UappiHTTP):
        self._session = session

    async def page(self, offset: int, limit: int) -> BrandPage:
        response = await self._session.request("list", params={"offset": offset, "limit": limit})
        return cast(BrandPage, json_collection(response, "list"))

    async def lookup(self, identifier: int | str) -> Brand:
        kind = "codigo" if isinstance(identifier, str) else "id"
        response = await self._session.request(
            "lookup", identifier=identifier, params={"identificador": kind}
        )
        return cast(Brand, json_object(response, "lookup"))
