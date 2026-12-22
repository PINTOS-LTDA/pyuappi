from .http import UappiHTTP
from .responses import json_list


class UappiMedia:
    def __init__(self, session: UappiHTTP):
        self._session = session

    async def execute(
        self, action: str, identifier: int | str | None = None, *, body: object
    ) -> list[dict[str, object]] | None:
        operation = "media." + action
        params: dict[str, str | int] = {}
        if identifier is not None:
            params["identificador"] = "sku" if isinstance(identifier, str) else "id"
        response = await self._session.request(
            operation, identifier=identifier, params=params, body=body
        )
        return None if action == "delete" else json_list(response, operation)
