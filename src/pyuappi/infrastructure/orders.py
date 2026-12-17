from ..errors import InvalidResponseError
from .http import UappiHTTP
from .responses import json_collection, json_object
from .routes import ORDER_ROUTES


def _valid_number(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _valid_blocked_order(order: dict[str, object]) -> bool:
    blocks = order.get("bloqueios")
    return (
        type(order.get("id")) is int
        and _valid_number(order.get("numeroPedido"))
        and isinstance(order.get("emailCliente"), str)
        and isinstance(order.get("dataEmissao"), str)
        and type(order.get("valorTotal")) in (int, float)
        and isinstance(blocks, list)
        and all(isinstance(block, dict) for block in blocks)
    )


class UappiOrders:
    def __init__(self, session: UappiHTTP):
        self._session = session

    async def execute(
        self,
        action: str,
        identifier: int | str | None = None,
        *,
        filters: dict[str, str | int] | None = None,
        body: object = None,
    ) -> dict[str, object] | None:
        operation = "orders." + action
        route = ORDER_ROUTES[operation]
        response = await self._session.request(
            operation, identifier=identifier, params=filters, body=body
        )
        if route.status == 204 or action == "update_blocking_status":
            return None
        if route.collection:
            data = json_collection(response, operation, paginated=route.collection == "pedidos")
        else:
            data = json_object(response, operation)

        if action == "blocking":
            orders = data["pedidos"]
            valid = isinstance(orders, list) and all(map(_valid_blocked_order, orders))
        elif route.collection == "pedidos":
            orders = data["pedidos"]
            valid = isinstance(orders, list) and all(
                _valid_number(order.get("numeroPedido")) for order in orders
            )
            if action == "queue":
                numbers = data.get("identificadoresFila")
                valid = valid and isinstance(numbers, list) and all(map(_valid_number, numbers))
        elif action == "update_composition":
            valid = type(data.get("id")) is int
        elif action == "get_composition_change":
            valid = (
                all(
                    type(data.get(key)) is int or _valid_number(data.get(key))
                    for key in ("id", "idPedidoItem", "idSubpedido")
                )
                and _valid_number(data.get("numeroPedido"))
                and _valid_number(data.get("numeroSubpedido"))
                and isinstance(data.get("dataAlteracao"), str)
            )
        else:
            valid = _valid_number(data.get("numeroPedido"))
        if not valid:
            raise InvalidResponseError(
                operation, response.status_code, response.headers.get("Request-Id")
            )
        return data
