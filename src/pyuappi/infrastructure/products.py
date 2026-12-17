from ..errors import InvalidResponseError
from .http import UappiHTTP
from .responses import json_collection, json_object
from .routes import ROUTES


class UappiProducts:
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
        operation = "products." + action
        route = ROUTES[operation]
        params = dict(filters or {})
        if identifier is not None and action in {
            "lookup",
            "attributes",
            "update",
            "update_hierarchy",
            "ack",
        }:
            params["identificador"] = "sku" if isinstance(identifier, str) else "id"

        response = await self._session.request(
            operation,
            identifier=identifier,
            params=params,
            body=body,
        )
        if route.status == 204:
            return None
        if route.collection:
            data = json_collection(
                response,
                operation,
                paginated=action != "update_hierarchy",
                # The reserve example and its field table use different names.
                alias="pedidos" if action == "reserves" else None,
            )
            valid = action not in {"queue", "stock_alert_queue"} or isinstance(
                data.get("identificadoresFila"), list
            )
        else:
            data = json_object(response, operation)
            valid = type(data.get("id")) is int
        if not valid:
            raise InvalidResponseError(
                operation, response.status_code, response.headers.get("Request-Id")
            )
        return data
