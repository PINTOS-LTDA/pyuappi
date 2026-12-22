from typing import Protocol

from ..pagination import validate_page
from .models import Warehouse, WarehouseInput, WarehousePage


class WarehouseGateway(Protocol):
    async def page(self, params: dict[str, str | int]) -> WarehousePage: ...

    async def lookup(self, warehouse_id: int) -> Warehouse: ...

    async def create(self, data: WarehouseInput) -> Warehouse: ...


def _validate_create(data: WarehouseInput) -> None:
    for key, maximum in (
        ("codigo", 50),
        ("razaoSocial", 250),
        ("nomeFantasia", 250),
        ("endereco", 250),
        ("numero", 50),
        ("bairro", 250),
        ("email", 100),
    ):
        value = data.get(key)
        if not isinstance(value, str) or not value.strip() or len(value) > maximum:
            raise ValueError(f"Missing or invalid {key}")
    cnpj = data.get("cnpj")
    if not isinstance(cnpj, str) or len(cnpj) != 14 or not cnpj.isascii() or not cnpj.isalnum():
        raise ValueError("Expected a 14-character alphanumeric CNPJ")
    cep = data.get("cep")
    if not isinstance(cep, str) or len(cep) != 8 or not cep.isascii() or not cep.isdigit():
        raise ValueError("Expected an 8-digit CEP")
    for key, maximum in (("telefone", 50), ("celular", 15)):
        value = data.get(key, "")
        if not isinstance(value, str) or len(value) > maximum:
            raise ValueError(f"Invalid {key}")
    if not isinstance(data.get("observacao", ""), str):
        raise ValueError("Invalid observacao")
    for key in ("idPais", "numeroTabela"):
        if key in data and type(data.get(key)) is not int:
            raise ValueError(f"Expected an integer {key}")
    for key in (
        "principal",
        "retirarNaLoja",
        "sincronizarEstoqueWapConnect",
        "vincularTodasPrioridades",
        "vincularTodasTabelasFrete",
    ):
        if key in data and not isinstance(data.get(key), bool):
            raise ValueError(f"Expected a boolean {key}")
    codes = data.get("cnaesBloqueados", [])
    if not isinstance(codes, list) or not all(type(code) is int for code in codes):
        raise ValueError("Expected a list of integer CNAEs")


class Warehouses:
    def __init__(self, gateway: WarehouseGateway):
        self._gateway = gateway

    async def list(
        self, offset: int = 0, limit: int = 100, *, codigo: str | None = None
    ) -> WarehousePage:
        validate_page(offset, limit)
        params: dict[str, str | int] = {"offset": offset, "limit": limit}
        if codigo is not None:
            if not isinstance(codigo, str) or not all(part.strip() for part in codigo.split("|")):
                raise ValueError("Expected nonempty warehouse codes separated by |")
            params["codigo"] = codigo
        return await self._gateway.page(params)

    async def get_by_id(self, warehouse_id: int) -> Warehouse:
        if type(warehouse_id) is not int or warehouse_id <= 0:
            raise ValueError("Expected a positive warehouse ID")
        return await self._gateway.lookup(warehouse_id)

    async def create(self, data: WarehouseInput) -> Warehouse:
        _validate_create(data)
        return await self._gateway.create(data)
