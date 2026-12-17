from collections.abc import Mapping, Sequence
from math import isfinite
from typing import Literal, Protocol, TypedDict, TypeVar, Unpack, cast

from ..pagination import validate_limit, validate_page
from ..products.models import BatchResult
from .models import (
    BlockingUpdate,
    CompositionChange,
    CompositionUpdate,
    InternalSaleInput,
    Order,
    OrderBlockingPage,
    OrderInfo,
    OrderInput,
    OrderPage,
    OrderQueue,
    OrderStatusUpdate,
    OrderTransactions,
)


class OrderGateway(Protocol):
    async def execute(
        self,
        action: str,
        identifier: int | str | None = None,
        *,
        filters: dict[str, str | int] | None = None,
        body: object = None,
    ) -> dict[str, object] | None: ...


class CommonFilters(TypedDict, total=False):
    status: int | Sequence[int]
    tipo: Literal["marketplace", "wapstore"]
    idMarketplaceSeller: int
    idArmazem: int | Sequence[int]
    codigoArmazem: str | Sequence[str]
    personalizacao: Literal["s", "n"]
    codigoUsuario: str
    emailUsuario: str
    idUsuario: int
    idAssinatura: int | Sequence[int]
    assinatura: bool


class OrderFilters(CommonFilters, total=False):
    origem: str | Sequence[str]
    dataEmissao: str | Sequence[str]
    order: Literal["id DESC", "id ASC"]
    dataHistorico: str | Sequence[str]
    idStatusRetroativo: int
    idStatusDesconsiderado: int
    tipoPreco: str
    preVenda: Literal["s", "n"]
    idCliente: int
    codigoCliente: str
    documentoCliente: str
    emailCliente: str


class QueueFilters(CommonFilters, total=False):
    possuiServico: bool


class BlockingFilters(TypedDict, total=False):
    status: Literal["pendente", "aprovado"]
    numeroPedido: str
    usuario: int | str
    identificador: Literal["id", "codigo", "email"]


def _filters(values: Mapping[str, object], schema: type) -> dict[str, str | int]:
    params: dict[str, str | int] = {}
    for key, value in values.items():
        if key not in schema.__annotations__:
            raise ValueError(f"Unknown filter: {key}")
        if key in {"assinatura", "possuiServico"}:
            if not isinstance(value, bool):
                raise ValueError(f"Expected boolean for {key}")
            params[key] = str(value).lower()
            continue
        if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
            if not value or any(type(v) not in (int, str) for v in value):
                raise ValueError(f"Invalid list for {key}")
            value = "|".join(map(str, value))
        if not isinstance(value, (int, str)) or isinstance(value, bool):
            raise ValueError(f"Invalid filter: {key}")
        parts = str(value).split("|")
        if not all(p.strip() for p in parts):
            raise ValueError(f"Empty filter: {key}")
        if key in {"origem", "dataEmissao", "dataHistorico", "idArmazem", "codigoArmazem"}:
            if len(parts) > 2:
                raise ValueError(f"At most two values for {key}")
        elif len(parts) > 1 and (
            schema is BlockingFilters or key not in {"status", "idAssinatura"}
        ):
            raise ValueError(f"Expected one value for {key}")
        if key == "origem" and any(p not in ("wapstore", "connect", "api") for p in parts):
            raise ValueError("Invalid origin")
        if key == "status" and schema is BlockingFilters and value not in ("pendente", "aprovado"):
            raise ValueError("Invalid blocking filter")
        params[key] = value
    return params


def _number(number: str, *reserved: str) -> str:
    if not isinstance(number, str) or not number.strip() or number in (".", "..", *reserved):
        raise ValueError("Invalid order number")
    return number


def _id(value: int) -> int:
    if type(value) is not int or value < 1:
        raise ValueError("Expected a positive integer")
    return value


def _freight(value: object) -> None:
    if (
        not isinstance(value, (float, int))
        or isinstance(value, bool)
        or not isfinite(value)
        or value < 0
    ):
        raise ValueError("Invalid freight")


T = TypeVar("T")


def _items(items: Sequence[T]) -> list[T]:
    if not isinstance(items, Sequence) or not items or isinstance(items, (str, bytes)):
        raise ValueError("Expected a nonempty batch")
    return list(items)


class Orders:
    def __init__(self, gateway: OrderGateway):
        self._gateway = gateway

    async def list(
        self, offset: int = 0, limit: int = 100, **filters: Unpack[OrderFilters]
    ) -> OrderPage:
        validate_page(offset, limit)
        params = _filters(filters, OrderFilters)
        params.update(offset=offset, limit=limit)
        return cast(OrderPage, await self._gateway.execute("list", filters=params))

    async def get(self, number: str) -> Order:
        return cast(Order, await self._gateway.execute("get", _number(number, "queue", "blocking")))

    async def transactions(self, number: str) -> OrderTransactions:
        return cast(OrderTransactions, await self._gateway.execute("transactions", _number(number)))

    async def create(self, data: OrderInput) -> Order:
        if (
            not isinstance(data, dict)
            or not OrderInput.__required_keys__.issubset(data)
            or not isinstance(data["valores"], dict)
            or not isinstance(data["itens"], list)
            or not data["itens"]
            or not all(isinstance(item, dict) for item in data["itens"])
        ):
            raise ValueError("Invalid order input")
        _id(data["idPedidoCanal"])
        _id(data["idStatus"])
        _freight(data["valores"].get("frete"))
        for item in data["itens"]:
            _id(item.get("quantidade", 0))
        return cast(Order, await self._gateway.execute("create", body=data))

    async def queue(self, limit: int = 100, **filters: Unpack[QueueFilters]) -> OrderQueue:
        params = _filters(filters, QueueFilters)
        params["limit"] = validate_limit(limit)
        return cast(OrderQueue, await self._gateway.execute("queue", filters=params))

    async def ack(self, number: str) -> None:
        await self._gateway.execute("ack", _number(number))

    async def ack_many(self, numbers: Sequence[str]) -> None:
        await self._gateway.execute(
            "ack_many", body={"pedidos": [_number(n) for n in _items(numbers)]}
        )

    async def update_status(self, number: str, data: OrderStatusUpdate) -> None:
        if not data or not all(isinstance(data.get(k), bool) for k in ("email", "sms")):
            raise ValueError("Expected email and sms flags")
        _id(data.get("status", 0))
        await self._gateway.execute("update_status", _number(number, "blocking"), body=data)

    async def create_internal_sale(self, data: InternalSaleInput) -> None:
        if (
            not isinstance(data, dict)
            or not InternalSaleInput.__required_keys__.issubset(data)
            or not isinstance(data["entrega"], dict)
            or not isinstance(data["itens"], list)
            or not data["itens"]
            or not all(isinstance(item, dict) for item in data["itens"])
        ):
            raise ValueError("Invalid internal sale input")
        _freight(data["entrega"].get("valorFrete"))
        for item in data["itens"]:
            _id(item.get("idProduto", 0))
            _id(item.get("quantidade", 0))
        await self._gateway.execute("create_internal_sale", body=data)

    async def update_more_info(self, number: str, items: Sequence[OrderInfo]) -> None:
        await self._gateway.execute(
            "update_more_info", _number(number), body={"informacoesAdicionais": _items(items)}
        )

    async def blocking(
        self, offset: int = 0, limit: int = 100, **filters: Unpack[BlockingFilters]
    ) -> OrderBlockingPage:
        validate_page(offset, limit)
        params = _filters(filters, BlockingFilters)
        params.update(offset=offset, limit=limit)
        return cast(OrderBlockingPage, await self._gateway.execute("blocking", filters=params))

    async def update_blocking_status(self, email: str, updates: Sequence[BlockingUpdate]) -> None:
        items = _items(updates)
        if not email.strip():
            raise ValueError("Expected user email")
        for item in items:
            _id(item.get("idBloqueio", 0))
            if item.get("status") not in ("pendente", "aprovado", "reprovado"):
                raise ValueError("Invalid blocking status")
            if item["status"] == "pendente" or "situacaoBloqueio" in item:
                if item.get("situacaoBloqueio") not in ("aguardando", "analise"):
                    raise ValueError("Expected situacaoBloqueio")
        await self._gateway.execute(
            "update_blocking_status", body={"usuario": {"email": email}, "bloqueios": items}
        )

    async def get_composition_change(self, composition_id: int) -> CompositionChange:
        return cast(
            CompositionChange,
            await self._gateway.execute("get_composition_change", _id(composition_id)),
        )

    async def update_composition(self, updates: Sequence[CompositionUpdate]) -> BatchResult:
        items = _items(updates)
        for item in items:
            _id(item.get("idPedidoItem", 0))
            change = item.get("alteracao")
            if not change or not ("quantidade" in change or "valorFrete" in change):
                raise ValueError("Expected quantity or freight")
            if "quantidade" in change:
                _id(change["quantidade"])
            if "valorFrete" in change:
                _freight(change["valorFrete"])
        return cast(
            BatchResult,
            await self._gateway.execute("update_composition", body={"composicao": items}),
        )

    async def remove_composition(self, item_ids: Sequence[int]) -> None:
        await self._gateway.execute(
            "remove_composition", body={"composicao": [_id(i) for i in _items(item_ids)]}
        )
