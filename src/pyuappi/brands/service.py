"""Brand queries and their application port."""

from typing import Protocol

from ..pagination import validate_page
from .models import Brand, BrandPage


class BrandReader(Protocol):
    async def page(self, offset: int, limit: int) -> BrandPage: ...
    async def lookup(self, identifier: int | str) -> Brand: ...


class Brands:
    def __init__(self, reader: BrandReader):
        self._reader = reader

    async def list(self, offset: int = 0, limit: int = 100) -> BrandPage:
        validate_page(offset, limit)
        return await self._reader.page(offset, limit)

    async def get_by_id(self, brand_id: int) -> Brand:
        if type(brand_id) is not int or brand_id <= 0:
            raise ValueError("brand_id must be a positive integer")
        return await self._reader.lookup(brand_id)

    async def get_by_code(self, code: str) -> Brand:
        if not isinstance(code, str) or not code.strip() or code in (".", ".."):
            raise ValueError("Invalid brand code")
        return await self._reader.lookup(code)
