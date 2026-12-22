from collections.abc import Sequence
from typing import Protocol, cast

from ..pagination import validate_page
from .models import (
    Category,
    CategoryBatchResult,
    CategoryBatchUpdate,
    CategoryInput,
    CategoryPage,
    CategoryUpdate,
)


class CategoryGateway(Protocol):
    async def execute(
        self,
        action: str,
        identifier: int | str | None = None,
        *,
        params: dict[str, str | int] | None = None,
        body: object = None,
    ) -> dict[str, object]: ...


def _id(value: object) -> int:
    if type(value) is not int or value <= 0:
        raise ValueError("Expected a positive category ID")
    return value


def _code(value: object) -> str:
    if not isinstance(value, str) or not value.strip() or value in (".", ".."):
        raise ValueError("Invalid category code")
    return value


def _validate_create(data: CategoryInput) -> None:
    for key in ("nome", "titulo", "descricao", "descricaoLonga"):
        value = data.get(key)
        if not isinstance(value, str) or not value:
            raise ValueError(f"Missing or invalid {key}")
    if not isinstance(data.get("ativo"), bool):
        raise ValueError("Expected a boolean ativo")


class Categories:
    def __init__(self, gateway: CategoryGateway):
        self._gateway = gateway

    async def list(self, offset: int = 0, limit: int = 100) -> CategoryPage:
        validate_page(offset, limit)
        params: dict[str, str | int] = {"offset": offset, "limit": limit}
        return cast(CategoryPage, await self._gateway.execute("list", params=params))

    async def get_by_id(self, category_id: int) -> Category:
        return cast(Category, await self._gateway.execute("lookup", _id(category_id)))

    async def get_by_code(self, code: str) -> Category:
        return cast(Category, await self._gateway.execute("lookup", _code(code)))

    async def create(self, data: CategoryInput) -> Category:
        _validate_create(data)
        return cast(Category, await self._gateway.execute("create", body=data))

    async def update(self, identifier: int | str, data: CategoryUpdate) -> Category:
        target = _code(identifier) if isinstance(identifier, str) else _id(identifier)
        return cast(Category, await self._gateway.execute("update", target, body=data))

    async def create_batch(self, items: Sequence[CategoryInput]) -> CategoryBatchResult:
        if not items or not all(isinstance(item, dict) for item in items):
            raise ValueError("Expected a nonempty collection of categories")
        for item in items:
            _validate_create(item)
        result = await self._gateway.execute("create_batch", body={"categorias": list(items)})
        return cast(CategoryBatchResult, result)

    async def update_batch(self, items: Sequence[CategoryBatchUpdate]) -> CategoryBatchResult:
        if not items or not all(isinstance(item, dict) for item in items):
            raise ValueError("Expected a nonempty collection of categories")
        for item in items:
            if item.get("identificador") == "id":
                _id(item.get("id"))
            elif item.get("identificador") == "codigo":
                _code(item.get("codigo"))
            else:
                raise ValueError("Expected identificador 'id' or 'codigo'")
        result = await self._gateway.execute("update_batch", body={"categorias": list(items)})
        return cast(CategoryBatchResult, result)
