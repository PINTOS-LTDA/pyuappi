from typing import NotRequired, TypedDict

from ..pagination import PaginationInfo


class _Fields(TypedDict):
    codigo: str
    razaoSocial: str
    nomeFantasia: str
    cnpj: str
    cep: str
    endereco: str
    numero: str
    bairro: str
    email: str
    vincularTodasPrioridades: NotRequired[bool]
    vincularTodasTabelasFrete: NotRequired[bool]
    celular: NotRequired[str]


class WarehouseInput(_Fields, total=False):
    idPais: int
    telefone: str
    numeroTabela: int
    principal: bool
    retirarNaLoja: bool
    sincronizarEstoqueWapConnect: bool
    cnaesBloqueados: list[int]
    observacao: str


class Warehouse(_Fields):
    id: int
    cidade: str
    estado: str
    telefone: str
    ativo: bool
    principal: bool
    retirarNaLoja: bool
    sincronizarEstoqueWapConnect: bool
    cnaesBloqueados: list[str | int]
    idMarketplaceSeller: str
    numeroTabela: str
    idTipoEstoque: int
    observacao: str


class WarehousePage(TypedDict):
    armazens: list[Warehouse]
    info: PaginationInfo
