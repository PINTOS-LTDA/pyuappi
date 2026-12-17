"""Casos de uso de produtos. IDs são inteiros e SKUs são strings."""

from collections.abc import Sequence
from typing import Literal, Protocol, TypeVar, cast

from ..pagination import validate_limit, validate_page
from .models import (
    AttributeGroup,
    AttributePage,
    BatchResult,
    ChannelUpdate,
    Indication,
    PairOffer,
    PairRemoval,
    PriceUpdate,
    Product,
    ProductHierarchy,
    ProductInput,
    ProductPage,
    ProductQueue,
    Reserve,
    ReservePage,
    StockAlertPage,
    StockAlertQueue,
    StockUpdate,
)


class ProductGateway(Protocol):
    async def execute(
        self,
        action: str,
        identifier: int | str | None = None,
        *,
        filters: dict[str, str | int] | None = None,
        body: object = None,
    ) -> dict[str, object] | None: ...


def _id(value: int) -> int:
    if type(value) is not int or value <= 0:
        raise ValueError("Expected a positive integer ID")
    return value


def _sku(value: str) -> str:
    if not isinstance(value, str) or not value.strip() or value in {".", ".."}:
        raise ValueError("Invalid SKU")
    return value


def _identifier(value: int | str) -> int | str:
    return _sku(value) if isinstance(value, str) else _id(value)


def _page(offset: int, limit: int) -> dict[str, str | int]:
    validate_page(offset, limit)
    return {"offset": offset, "limit": limit}


T = TypeVar("T")


def _items(items: Sequence[T]) -> list[T]:
    if not items or isinstance(items, (str, bytes)):
        raise ValueError("Expected a nonempty collection")
    return list(items)


class Products:
    def __init__(self, gateway: ProductGateway):
        self._gateway = gateway

    async def list(
        self,
        offset: int = 0,
        limit: int = 100,
        *,
        sku: str | Sequence[str] | None = None,
    ) -> ProductPage:
        filters = _page(offset, limit)
        if sku is not None:
            if not sku:
                raise ValueError("Expected at least one SKU")
            filters["sku"] = _sku(sku) if isinstance(sku, str) else "|".join(map(_sku, sku))
        return cast(ProductPage, await self._gateway.execute("list", filters=filters))

    async def get_by_id(self, product_id: int) -> Product:
        return cast(Product, await self._gateway.execute("lookup", _id(product_id)))

    async def get_by_sku(self, sku: str) -> Product:
        return cast(Product, await self._gateway.execute("lookup", _sku(sku)))

    async def attributes(
        self, identifier: int | str, offset: int = 0, limit: int = 100
    ) -> AttributePage:
        return cast(
            AttributePage,
            await self._gateway.execute(
                "attributes",
                _identifier(identifier),
                filters=_page(offset, limit),
            ),
        )

    async def _write(
        self, action: str, data: ProductInput, identifier: int | str | None = None
    ) -> Product:
        if not isinstance(data, dict) or not data:
            raise ValueError("Expected product fields")
        return cast(Product, await self._gateway.execute(action, identifier, body=data))

    async def create(self, data: ProductInput) -> Product:
        return await self._write("create", data)

    async def create_list(self, data: ProductInput) -> Product:
        return await self._write("create_list", data)

    async def create_bundle(self, data: ProductInput) -> Product:
        return await self._write("create_bundle", data)

    async def update(self, identifier: int | str, data: ProductInput) -> Product:
        return await self._write("update", data, _identifier(identifier))

    async def update_list(self, product_id: int, data: ProductInput) -> Product:
        return await self._write("update_list", data, _id(product_id))

    async def update_bundle(self, product_id: int, data: ProductInput) -> Product:
        return await self._write("update_bundle", data, _id(product_id))

    async def update_hierarchy(
        self,
        identifier: int | str,
        attributes: Sequence[AttributeGroup],
    ) -> ProductHierarchy:
        return cast(
            ProductHierarchy,
            await self._gateway.execute(
                "update_hierarchy",
                _identifier(identifier),
                body={"atributos": _items(attributes)},
            ),
        )

    async def _batch(self, action: str, key: str, items: Sequence[object]) -> BatchResult:
        return cast(BatchResult, await self._gateway.execute(action, body={key: _items(items)}))

    async def update_stock(self, items: Sequence[StockUpdate]) -> BatchResult:
        return await self._batch("update_stock", "estoques", items)

    async def update_prices(self, items: Sequence[PriceUpdate]) -> BatchResult:
        return await self._batch("update_prices", "precos", items)

    async def assign_channels(self, items: Sequence[ChannelUpdate]) -> BatchResult:
        return await self._batch("assign_channels", "canais", items)

    async def add_indications(self, items: Sequence[Indication]) -> BatchResult:
        return await self._batch("add_indications", "indicacoes", items)

    async def remove_indications(self, items: Sequence[Indication]) -> BatchResult:
        return await self._batch("remove_indications", "indicacoes", items)

    async def create_pair_offers(self, items: Sequence[PairOffer]) -> BatchResult:
        return await self._batch("create_pair_offers", "compreJunto", items)

    async def update_pair_offers(self, items: Sequence[PairOffer]) -> BatchResult:
        return await self._batch("update_pair_offers", "compreJunto", items)

    async def remove_pair_offers(self, items: Sequence[PairRemoval]) -> BatchResult:
        return await self._batch("remove_pair_offers", "compreJunto", items)

    async def reserves(
        self,
        offset: int = 0,
        limit: int = 100,
        *,
        status: Literal["ativo", "inativo"] | None = None,
        origem: str | None = None,
    ) -> ReservePage:
        filters = _page(offset, limit)
        if status is not None:
            if status not in ("ativo", "inativo"):
                raise ValueError("Invalid reserve status")
            filters["status"] = status
        if origem is not None:
            filters["origem"] = origem
        return cast(ReservePage, await self._gateway.execute("reserves", filters=filters))

    async def get_reserve(self, reserve_id: int) -> Reserve:
        return cast(Reserve, await self._gateway.execute("reserve", _id(reserve_id)))

    async def queue(
        self,
        limit: int = 100,
        *,
        data_atualizacao: str | None = None,
        servico: bool | None = None,
        id_armazem: int | None = None,
        id_atributo: int | None = None,
    ) -> ProductQueue:
        filters: dict[str, str | int] = {"limit": validate_limit(limit)}
        if data_atualizacao is not None:
            filters["dataAtualizacao"] = data_atualizacao
        if servico is not None:
            if not isinstance(servico, bool):
                raise ValueError("servico must be a boolean")
            filters["servico"] = str(servico).lower()
        if id_armazem is not None:
            filters["idArmazem"] = _id(id_armazem)
        if id_atributo is not None:
            filters["idAtributo"] = _id(id_atributo)
        return cast(ProductQueue, await self._gateway.execute("queue", filters=filters))

    async def ack(self, identifier: int | str) -> None:
        await self._gateway.execute("ack", _identifier(identifier))

    async def ack_many(self, identifiers: Sequence[int | str]) -> None:
        values = _items(identifiers)
        if not all(type(value) is type(values[0]) for value in values):
            raise ValueError("Use either IDs or SKUs in one request")
        kind = "sku" if isinstance(values[0], str) else "id"
        await self._gateway.execute(
            "ack_many",
            filters={"identificador": kind},
            body={"produtos": [_identifier(value) for value in values]},
        )

    async def stock_alerts(self, offset: int = 0, limit: int = 100) -> StockAlertPage:
        return cast(
            StockAlertPage,
            await self._gateway.execute("stock_alerts", filters=_page(offset, limit)),
        )

    async def stock_alert_queue(self, limit: int = 100) -> StockAlertQueue:
        return cast(
            StockAlertQueue,
            await self._gateway.execute(
                "stock_alert_queue",
                filters={"limit": validate_limit(limit)},
            ),
        )

    async def ack_stock_alert(self, alert_id: int | str) -> None:
        if isinstance(alert_id, str):
            if not alert_id.isascii() or not alert_id.isdecimal():
                raise ValueError("Expected a numeric stock alert ID")
            alert_id = int(alert_id)
        await self._gateway.execute("ack_stock_alert", _id(alert_id))
