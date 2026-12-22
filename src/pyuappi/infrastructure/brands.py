from ..brands.service import BrandAction
from .http import UappiHTTP
from .responses import json_collection, json_object


class UappiBrands:
    def __init__(self, session: UappiHTTP):
        self._session = session

    async def execute(
        self,
        action: BrandAction,
        identifier: int | str | None = None,
        *,
        params: dict[str, str | int] | None = None,
    ) -> dict[str, object]:
        operation = "brands." + action
        if identifier is not None:
            params = {"identificador": "codigo" if isinstance(identifier, str) else "id"}
        response = await self._session.request(operation, identifier=identifier, params=params)
        if action == "list":
            return json_collection(response, operation)
        return json_object(response, operation)
