from typing import Literal, NotRequired, TypedDict

from .catalog import Discounts


class BatchResult(TypedDict):
    id: int


class BatchTarget(TypedDict, total=False):
    sku: str
    idProduto: int
    idAtributoSimples: int


class StockUpdate(BatchTarget):
    estoque: int
    idArmazem: NotRequired[int]


class PriceUpdate(BatchTarget):
    precoPor: float
    precoDe: NotRequired[float]
    precoDefault: NotRequired[bool]
    precoCusto: NotRequired[float]
    precoEspecial: NotRequired[float]
    dadosDescontoVista: NotRequired[Discounts]


class ChannelUpdate(BatchTarget):
    idCanalVenda: int
    precoDe: NotRequired[float]
    precoPor: NotRequired[float]
    multiploVenda: NotRequired[int]
    editarPreco: NotRequired[bool]


class RelatedProduct(TypedDict, total=False):
    skuProduto: str
    idProduto: int


class Indication(RelatedProduct, total=False):
    skusIndicados: list[str]
    idsProdutosIndicados: list[int]


class OfferItem(TypedDict):
    skuProdutoIndicado: NotRequired[str]
    idProdutoIndicado: NotRequired[int]
    tipoValor: Literal["valor", "porcentagem"]
    valorDesconto: float


class PairOffer(RelatedProduct):
    produtosCompreJunto: list[OfferItem]


class PairRemoval(RelatedProduct, total=False):
    skusProdutosIndicados: list[str]
    idsProdutosIndicados: list[int]
