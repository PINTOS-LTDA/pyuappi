from .http import UappiHTTP
from .responses import json_collection, json_object
from .routes import ROUTES


class UappiCategories:
    def __init__(self, session: UappiHTTP):
        self._session = session

    async def execute(
        self,
        action: str,
        identifier: int | str | None = None,
        *,
        params: dict[str, str | int] | None = None,
        body: object = None,
    ) -> dict[str, object]:
        operation = "categories." + action
        if identifier is not None:
            params = {"identificador": "codigo" if isinstance(identifier, str) else "id"}
        response = await self._session.request(
            operation, identifier=identifier, params=params, body=body
        )
        if ROUTES[operation].collection:
            return json_collection(response, operation, paginated=action == "list")
        return json_object(response, operation)
