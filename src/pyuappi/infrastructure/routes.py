from typing import NamedTuple
from urllib.parse import quote

from ..errors import (
    APIError,
    BrandNotFoundError,
    CategoryNotFoundError,
    ProductNotFoundError,
    UappiError,
    WarehouseNotFoundError,
)


class Route(NamedTuple):
    method: str
    path: str
    rpm: int = 60
    status: int = 200
    collection: str | None = None
    not_found: type[UappiError] = APIError

    def url(self, identifier: int | str | None = None) -> str:
        path = self.path
        if identifier is not None:
            path = path.format(quote(str(identifier), safe=""))
        return "v2/" + path


# Each operation owns one quota across all filters, identifiers and retries.
PRODUCT_ROUTES = {
    "products.list": Route("GET", "products", 120, collection="produtos"),
    "products.lookup": Route("GET", "products/{}", not_found=ProductNotFoundError),
    "products.attributes": Route("GET", "products/{}/attributes", 10_000, collection="atributos"),
    "products.create": Route("POST", "products"),
    "products.create_list": Route("POST", "products-list"),
    "products.create_bundle": Route("POST", "products-conjunct"),
    "products.update": Route("PUT", "products/{}"),
    "products.update_list": Route("PUT", "products-list/{}"),
    "products.update_bundle": Route("PUT", "products-conjunct/{}"),
    "products.update_stock": Route("PUT", "products/stock-batch", status=201),
    "products.update_prices": Route("PUT", "products/price-batch", status=201),
    "products.update_hierarchy": Route(
        "PUT", "products/attributes-hierarchy/{}", collection="hierarquiaProdutos"
    ),
    "products.assign_channels": Route("POST", "products/sales-channel-batch", status=201),
    "products.add_indications": Route("POST", "products/indications-batch", status=201),
    "products.remove_indications": Route("DELETE", "products/indications-batch", status=201),
    "products.create_pair_offers": Route("POST", "products/pair-offers-batch", status=201),
    "products.update_pair_offers": Route("PUT", "products/pair-offers-batch", status=201),
    "products.remove_pair_offers": Route("DELETE", "products/pair-offers-batch", status=201),
    "products.reserves": Route("GET", "products/reserves", 120, collection="reservas"),
    "products.reserve": Route("GET", "products/reserves/{}"),
    "products.queue": Route("GET", "products/queue", 120, collection="produtos"),
    "products.ack": Route("DELETE", "products/queue/{}", 12_000, 204),
    "products.ack_many": Route("DELETE", "products/queue", 1_000, 204),
    "products.stock_alerts": Route("GET", "products/stock-alerts", 240, collection="alertas"),
    # Uappi omits RPM for this GET. Use 60 locally until the store confirms a quota.
    "products.stock_alert_queue": Route(
        "GET", "products/stock-alerts/queue", 60, collection="alertas"
    ),
    "products.ack_stock_alert": Route("DELETE", "products/stock-alerts/queue/{}", 12_000, 204),
}

ORDER_ROUTES = {
    "orders.list": Route("GET", "orders", 120, collection="pedidos"),
    "orders.get": Route("GET", "orders/{}"),
    "orders.transactions": Route("GET", "orders/{}/payments/transactions", collection="transacoes"),
    "orders.create": Route("POST", "orders", status=201),
    "orders.queue": Route("GET", "orders/queue", 120, collection="pedidos"),
    "orders.ack": Route("DELETE", "orders/queue/{}", 12_000, 204),
    "orders.ack_many": Route("DELETE", "orders/queue", 1_000, 204),
    "orders.update_status": Route("PUT", "orders/{}/status", status=204),
    "orders.create_internal_sale": Route("POST", "orders/internal-sale", status=204),
    "orders.update_more_info": Route("PUT", "orders/{}/more-info", status=204),
    "orders.blocking": Route("GET", "orders/blocking", 120, collection="pedidos"),
    "orders.update_blocking_status": Route("PUT", "orders/blocking/status", 120),
    "orders.get_composition_change": Route(
        "GET", "orders/change-composition/{}", collection="historicoAlteracoes"
    ),
    "orders.update_composition": Route("PUT", "orders/change-composition-batch"),
    "orders.remove_composition": Route("DELETE", "orders/change-composition-batch", status=204),
}

CATEGORY_ROUTES = {
    "categories.list": Route("GET", "categories", 120, collection="categorias"),
    "categories.lookup": Route("GET", "categories/{}", not_found=CategoryNotFoundError),
    "categories.create": Route("POST", "categories", 120, status=201),
    "categories.update": Route("PUT", "categories/{}", 120),
    "categories.create_batch": Route("POST", "categories/batch", 120, collection="categorias"),
    "categories.update_batch": Route("PUT", "categories/batch", 120, collection="categorias"),
}

MEDIA_ROUTES = {
    "media.create": Route("POST", "media/products/{}", 10),
    "media.update": Route("PUT", "media/products/{}", 120),
    "media.delete": Route("DELETE", "media/products", 120, status=204),
}

WAREHOUSE_ROUTES = {
    "warehouses.list": Route("GET", "warehouses", 240, collection="armazens"),
    "warehouses.lookup": Route("GET", "warehouses/{}", not_found=WarehouseNotFoundError),
    "warehouses.create": Route("POST", "warehouses", status=201),
}

ROUTES = {
    **WAREHOUSE_ROUTES,
    **MEDIA_ROUTES,
    **CATEGORY_ROUTES,
    **ORDER_ROUTES,
    "auth": Route("POST", "auth", 30, status=201),
    # Preserve the original operation names exposed by brand errors.
    "list": Route("GET", "brands", 120, collection="marcas"),
    "lookup": Route("GET", "brands/{}", not_found=BrandNotFoundError),
    **PRODUCT_ROUTES,
}
