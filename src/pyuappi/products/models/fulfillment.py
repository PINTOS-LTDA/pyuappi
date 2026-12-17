from typing import NotRequired, TypedDict

from ...pagination import PaginationInfo


class ReserveUser(TypedDict):
    id: int
    nome: str


class ReserveCustomer(ReserveUser):
    email: str
    cpfCnpj: str
    telefone: str
    celular: str


class ReserveWarehouse(TypedDict):
    id: int
    codigoInterno: str
    razaoSocial: str
    nomeFantasia: str


class ReserveItem(TypedDict):
    idProduto: int
    idAtributoSimples: int
    sku: str
    nome: str
    descricao: str
    qtd: int
    armazem: ReserveWarehouse


class Reserve(TypedDict):
    id: int
    origem: str
    ativo: bool
    dataCriacao: str
    dataFinalizacao: str | None
    observacao: str
    autor: ReserveUser
    usuarioVinculado: ReserveUser
    cliente: ReserveCustomer
    itens: list[ReserveItem]


class ReservePage(TypedDict):
    info: PaginationInfo
    reservas: NotRequired[list[Reserve]]
    pedidos: NotRequired[list[Reserve]]


class AlertCustomer(TypedDict):
    nome: str
    email: str
    telefone: str
    observacao: str


class AlertProduct(TypedDict):
    idProduto: int
    nomeProduto: str
    skuProduto: str


class StockAlert(TypedDict):
    id: int
    cliente: AlertCustomer
    produto: AlertProduct
    respondidoSistema: bool
    respondidoManualmente: bool
    dataSolicitacao: str


class StockAlertPage(TypedDict):
    alertas: list[StockAlert]
    info: PaginationInfo


class QueueInfo(TypedDict):
    filtros: dict[str, object] | list[object]
    limit: int
    exibindo: int
    total: int


class StockAlertQueue(TypedDict):
    alertas: list[StockAlert]
    identificadoresFila: list[str | int]
    info: QueueInfo
