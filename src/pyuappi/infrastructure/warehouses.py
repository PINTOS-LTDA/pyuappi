from typing import cast

from ..warehouses.models import Warehouse, WarehouseInput, WarehousePage
from .http import UappiHTTP
from .responses import json_collection, json_object


class UappiWarehouses:
    def __init__(self, session: UappiHTTP):
        self._session = session

    async def page(self, params: dict[str, str | int]) -> WarehousePage:
        response = await self._session.request("warehouses.list", params=params)
        return cast(WarehousePage, json_collection(response, "warehouses.list"))

    async def lookup(self, warehouse_id: int) -> Warehouse:
        response = await self._session.request("warehouses.lookup", identifier=warehouse_id)
        return cast(Warehouse, json_object(response, "warehouses.lookup"))

    async def create(self, data: WarehouseInput) -> Warehouse:
        response = await self._session.request("warehouses.create", body=data)
        return cast(Warehouse, json_object(response, "warehouses.create"))
