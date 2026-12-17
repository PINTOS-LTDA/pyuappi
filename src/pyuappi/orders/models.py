from typing import Literal, NotRequired, Required, TypedDict

from ..pagination import PaginationInfo
from ..products.models import QueueInfo


class OrderDetails(TypedDict, total=False):
    numeroPedidoBase: str
    subpedido: int
    qtdSubpedidos: int
    subpedidos: list[str]
    marketplace: bool
    armazem: dict[str, object]
    seller: dict[str, object]


class Order(TypedDict, total=False):
    numeroPedido: Required[str]
    idPedido: int
    idPagamento: int
    canal: str
    idCanalVenda: int
    parceiroCanal: str
    dataEmissao: str
    moeda: str
    detalhes: OrderDetails
    status: dict[str, object]
    cliente: dict[str, object]
    entrega: dict[str, object]
    faturamento: dict[str, object]
    valores: dict[str, float]
    itens: list[dict[str, object]]
    pagamento: list[dict[str, object]]


class OrderPage(TypedDict):
    pedidos: list[Order]
    info: PaginationInfo


class OrderQueue(TypedDict):
    pedidos: list[Order]
    identificadoresFila: list[str]
    info: QueueInfo


class OrderTransactions(TypedDict):
    numeroPedido: str
    transacoes: list[dict[str, object]]


class OrderItem(TypedDict):
    sku: str
    nome: str
    tipo: Literal["lista", "padrao"]
    quantidade: int
    valor: float


class OrderInput(TypedDict):
    idPedidoCanal: int
    prefixoPedido: str
    canalVendaPedido: NotRequired[str | int]
    parceiroCanal: str
    idStatus: int
    dataEmissao: str
    cliente: dict[str, object]
    intermediador: NotRequired[dict[str, object]]
    entrega: dict[str, object]
    faturamento: NotRequired[dict[str, object]]
    valores: dict[str, float]
    itens: list[OrderItem]
    pagamento: dict[str, object]


class InternalSaleItem(TypedDict):
    idProduto: int
    idAtributoValor: int
    quantidade: int


class InternalSaleDetails(TypedDict):
    idUsuario: int
    enviarEmail: bool
    observacao: NotRequired[str]


class InternalSaleInput(TypedDict):
    idSite: NotRequired[int]
    idCanalVenda: NotRequired[int]
    vendaInterna: InternalSaleDetails
    cliente: dict[str, object]
    entrega: dict[str, object]
    itens: list[InternalSaleItem]
    descontos: NotRequired[dict[str, str]]


class OrderStatusUpdate(TypedDict, total=False):
    status: Required[int]
    email: Required[bool]
    sms: Required[bool]
    dataOcorrencia: str
    nfeNumero: str
    nfeChave: str
    nfeSerie: str
    nfeXml: str
    nfeUrl: str
    codigoRastreio: str
    codigoLogisticaReversa: str
    linkRastreio: str
    obs: str
    enviarObsCliente: bool


class OrderInfo(TypedDict):
    hash: str
    valor: str


class BlockedOrder(TypedDict):
    id: int
    numeroPedido: str
    emailCliente: str
    dataEmissao: str
    valorTotal: float
    bloqueios: list[dict[str, object]]


class OrderBlockingPage(TypedDict):
    pedidos: list[BlockedOrder]
    info: PaginationInfo


class BlockingUpdate(TypedDict):
    idBloqueio: int
    status: Literal["pendente", "aprovado", "reprovado"]
    observacao: NotRequired[str]
    situacaoBloqueio: NotRequired[Literal["aguardando", "analise"]]


class CompositionChange(TypedDict):
    id: str | int
    idPedidoItem: str | int
    idSubpedido: str | int
    numeroPedido: str
    numeroSubpedido: str
    dataAlteracao: str
    historicoAlteracoes: list[dict[str, object]]


class CompositionFields(TypedDict, total=False):
    quantidade: int
    valorFrete: float


class CompositionUpdate(TypedDict):
    idPedidoItem: int
    alteracao: CompositionFields
