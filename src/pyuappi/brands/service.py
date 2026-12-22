"""Brand queries and their application port."""

from typing import Literal, Protocol, cast

from ..pagination import validate_page
from .models import Brand, BrandPage

BrandAction = Literal["list", "lookup"]


class BrandGateway(Protocol):
    async def execute(
        self,
        action: BrandAction,
        identifier: int | str | None = None,
        *,
        params: dict[str, str | int] | None = None,
    ) -> dict[str, object]: ...


class Brands:
    def __init__(self, gateway: BrandGateway):
        self._gateway = gateway

    async def list(self, offset: int = 0, limit: int = 100) -> BrandPage:
        validate_page(offset, limit)
        params: dict[str, str | int] = {"offset": offset, "limit": limit}
        return cast(BrandPage, await self._gateway.execute("list", params=params))

    async def get_by_id(self, brand_id: int) -> Brand:
        if type(brand_id) is not int or brand_id <= 0:
            raise ValueError("brand_id must be a positive integer")
        return cast(Brand, await self._gateway.execute("lookup", brand_id))

    async def get_by_code(self, code: str) -> Brand:
        if not isinstance(code, str) or not code.strip() or code in (".", ".."):
            raise ValueError("Invalid brand code")
        return cast(Brand, await self._gateway.execute("lookup", code))
