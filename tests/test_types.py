"""Public type contract. Also checked against the installed wheel with mypy."""

from typing import assert_type
from unittest import IsolatedAsyncioTestCase

from pyuappi import (
    AttributePage,
    BatchResult,
    Brand,
    BrandPage,
    Category,
    CategoryBatchResult,
    CategoryBatchUpdate,
    CategoryInput,
    CategoryPage,
    CategoryUpdate,
    CompositionChange,
    MediaInput,
    MediaResult,
    MediaUpdate,
    Order,
    OrderBlockingPage,
    OrderPage,
    OrderQueue,
    OrderTransactions,
    PaginationInfo,
    Product,
    ProductPage,
    ProductQueue,
    ReservePage,
    StockAlertQueue,
    UappiClient,
    Warehouse,
    WarehouseInput,
    WarehousePage,
    brands,
    pagination,
)
from pyuappi.brands import BrandGateway, Brands
from pyuappi.brands.service import BrandAction
from pyuappi.products import models


async def check_consumer(client: UappiClient) -> None:
    page = assert_type(await client.brands.list(), BrandPage)
    assert_type(page["info"], PaginationInfo)
    assert_type(page["info"]["total"], int)
    assert_type(page["marcas"], list[Brand])
    brand = assert_type(await client.brands.get_by_id(7), Brand)
    assert_type(await client.brands.get_by_code("0012"), Brand)
    assert_type(brand["ativo"], bool)
    assert_type(brand["dataCadastro"], str)
    assert_type(brand.get("canaisVenda"), dict[str, object] | None)


async def check_warehouses(client: UappiClient, data: WarehouseInput) -> None:
    warehouses = client.warehouses
    page = assert_type(await warehouses.list(codigo="0001|0002"), WarehousePage)
    assert_type(page["info"], PaginationInfo)
    assert_type(page["armazens"], list[Warehouse])
    warehouse = assert_type(await warehouses.get_by_id(7), Warehouse)
    assert_type(warehouse["cnaesBloqueados"], list[str | int])
    assert_type(data.get("cnaesBloqueados"), list[int] | None)
    assert_type(await warehouses.create(data), Warehouse)


async def check_categories(client: UappiClient, data: CategoryInput) -> None:
    categories = client.categories
    page = assert_type(await categories.list(), CategoryPage)
    assert_type(page["categorias"], list[Category])
    assert_type(page["info"], PaginationInfo)
    category = assert_type(await categories.get_by_id(7), Category)
    assert_type(category.get("canaisVenda"), list[int] | None)
    assert_type(await categories.get_by_code("001"), Category)
    assert_type(await categories.create(data), Category)
    change: CategoryUpdate = {"codigo": "", "canaisVenda": [0]}
    assert_type(await categories.update(7, change), Category)
    assert_type(await categories.create_batch([data]), CategoryBatchResult)
    item: CategoryBatchUpdate = {"identificador": "codigo", "codigo": "001", "ativo": False}
    assert_type(await categories.update_batch([item]), CategoryBatchResult)


async def check_products(client: UappiClient) -> None:
    products = client.products
    page = assert_type(await products.list(sku=["a", "b"]), ProductPage)
    assert_type(page["produtos"], list[Product])
    product = assert_type(await products.get_by_sku("0012"), Product)
    assert_type(product["estoque"], int)
    assert_type(product["armazens"][0]["principal"], bool)
    assert_type(await products.get_by_id(1), Product)
    assert_type(await products.attributes("abc"), AttributePage)
    assert_type(await products.reserves(), ReservePage)
    assert_type(await products.stock_alert_queue(), StockAlertQueue)
    assert_type(await products.queue(), ProductQueue)
    assert_type(await products.update_stock([{"sku": "abc", "estoque": 0}]), BatchResult)
    assert_type(await products.update(1, {"ativo": False}), Product)


async def check_media(client: UappiClient) -> None:
    images: list[MediaInput] = [
        {"tipo": "imagem", "url": "https://example.org/a.jpg"},
        {"tipo": "imagem", "arquivoCodificado": "YQ=="},
    ]
    result = assert_type(await client.media.create("0012", images), list[MediaResult])
    change: MediaUpdate = {"id": result[0]["id"], "ordem": 1}
    assert_type(await client.media.update(12, [change]), list[MediaResult])
    assert_type(await client.media.delete([change["id"]]), None)


async def check_orders(client: UappiClient) -> None:
    orders = client.orders
    assert_type(await orders.list(status=[1, 2], assinatura=False), OrderPage)
    assert_type(await orders.get("001-2"), Order)
    assert_type(await orders.queue(possuiServico=True), OrderQueue)
    assert_type(await orders.transactions("001-2"), OrderTransactions)
    assert_type(await orders.blocking(usuario=1), OrderBlockingPage)
    assert_type(await orders.get_composition_change(1), CompositionChange)
    assert_type(
        await orders.update_composition([{"idPedidoItem": 1, "alteracao": {"valorFrete": 0}}]),
        BatchResult,
    )


class ApplicationTests(IsolatedAsyncioTestCase):
    def test_public_model_imports(self) -> None:
        self.assertIs(brands.Brand, Brand)
        self.assertIs(brands.BrandPage, BrandPage)
        self.assertIs(pagination.PaginationInfo, PaginationInfo)
        self.assertIs(models.Product, Product)
        self.assertIs(models.BatchResult, BatchResult)
        self.assertIs(models.ReservePage, ReservePage)

    async def test_application_preserves_identifier_kind(self) -> None:
        # The application can run without an HTTP client or credentials.
        class Gateway:
            async def execute(
                self,
                action: BrandAction,
                identifier: int | str | None = None,
                *,
                params: dict[str, str | int] | None = None,
            ) -> dict[str, object]:
                seen.append((action, identifier, params))
                raise LookupError

        seen: list[tuple[str, int | str | None, dict[str, str | int] | None]] = []
        gateway: BrandGateway = Gateway()
        service = Brands(gateway)
        with self.assertRaises(LookupError):
            await service.list(offset=20, limit=10)
        with self.assertRaises(LookupError):
            await service.get_by_code("0012")
        with self.assertRaises(LookupError):
            await service.get_by_id(12)
        self.assertEqual(
            seen,
            [
                ("list", None, {"offset": 20, "limit": 10}),
                ("lookup", "0012", None),
                ("lookup", 12, None),
            ],
        )
