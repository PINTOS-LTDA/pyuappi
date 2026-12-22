from typing import Self

import httpx

from .brands import Brands
from .categories import Categories
from .infrastructure.brands import UappiBrandReader
from .infrastructure.categories import UappiCategories
from .infrastructure.http import UappiHTTP
from .infrastructure.media import UappiMedia
from .infrastructure.orders import UappiOrders
from .infrastructure.products import UappiProducts
from .infrastructure.warehouses import UappiWarehouses
from .media import Media
from .orders import Orders
from .products import Products
from .warehouses import Warehouses


class UappiClient:
    """Share one client per credential pair on a single asyncio event loop."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        secret_key: str,
        timeout: float = 90,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self._session = UappiHTTP(
            base_url=base_url,
            api_key=api_key,
            secret_key=secret_key,
            timeout=timeout,
            transport=transport,
        )
        self.categories = Categories(UappiCategories(self._session))
        self.media = Media(UappiMedia(self._session))
        self.products = Products(UappiProducts(self._session))
        self.orders = Orders(UappiOrders(self._session))
        self.brands = Brands(UappiBrandReader(self._session))
        self.warehouses = Warehouses(UappiWarehouses(self._session))

    async def __aenter__(self) -> Self:
        self._session.check_open()
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._session.aclose()
