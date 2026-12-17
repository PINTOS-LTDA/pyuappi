from typing import NotRequired, TypedDict

from ...pagination import PaginationInfo


class Discounts(TypedDict, total=False):
    descontoGeral: float
    descontoBoleto: float
    descontoPix: float
    descontoDeposito: float
    descontoCartao: float


class Prices(TypedDict, total=False):
    precoDe: float
    precoPor: float
    precoCusto: float
    precoEspecial: float
    precoDefault: bool
    editarPreco: bool
    origemEditarPreco: str
    dadosDescontoVista: Discounts


class Dimensions(TypedDict, total=False):
    altura: float
    largura: float
    comprimento: float
    peso: float
    dimensaoDefault: bool


class Seller(TypedDict, total=False):
    id: int
    nome: str
    cnpj: str
    email: str
    telefone: str


class Warehouse(TypedDict):
    id: int
    codigoInterno: str
    nome: str
    principal: bool
    seller: Seller | list[Seller]
    estoque: int


class SalesChannel(TypedDict):
    id: int
    nome: str
    codigo: str
    precos: Prices


class AttributeInput(TypedDict):
    id: int
    sku: NotRequired[str]
    ean: NotRequired[str]
    mpn: NotRequired[str]
    precos: NotRequired[Prices]
    dimensoes: NotRequired[Dimensions]


class ProductAttribute(AttributeInput):
    estoque: int
    armazens: list[Warehouse]
    canais: list[SalesChannel]
    dataCriacao: str


class AttributeGroup(TypedDict):
    idAtributoUnico: int
    sku: NotRequired[str]
    ean: NotRequired[str]
    atributosSimples: NotRequired[list[AttributeInput]]


class MediaItem(TypedDict):
    id: int
    url: str
    ordem: int
    label: str
    descricao: NotRequired[str]


class Media(TypedDict):
    imagens: list[MediaItem]
    full: list[MediaItem]
    arquivos: list[MediaItem]
    manuais: list[MediaItem]


class BadgePeriod(TypedDict):
    inicio: str
    fimIndeterminado: bool
    fim: str


class Badge(TypedDict):
    id: int
    posicao: dict[str, str]
    periodo: BadgePeriod


class ComponentItem(TypedDict, total=False):
    id: int
    idProduto: int
    iniciarSelecionado: bool
    permitirAlterarQuantidade: bool
    quantidadeMinima: int
    quantidadeMaxima: int
    quantidadeInicial: int
    valorIncremento: int


class Component(TypedDict, total=False):
    id: int
    idComponente: int
    label: str
    obrigatorio: bool
    ordem: int
    configurarPorProduto: bool
    permitirMultiplaEscolha: bool
    permitirAlterarQuantidade: bool
    quantidade: int
    quantidadeMinima: int
    quantidadeMaxima: int
    valorIncremento: int
    produtos: list[ComponentItem]


class BundlePrice(TypedDict):
    aplicacaoPreco: str
    valor: NotRequired[float]


class Bundle(TypedDict, total=False):
    id: int
    venderProdutoIndisponivel: bool
    preco: BundlePrice
    componentes: list[Component]


class ListPrice(TypedDict, total=False):
    aplicacaoDesconto: str
    tipoDesconto: str
    tipoPrecoProduto: str
    descontoVista: float
    valor: float


class ListItem(TypedDict, total=False):
    id: int
    sku: str
    nome: str
    idAtributoSimples: int
    quantidade: int
    precoPor: float
    precoFinal: float
    percentualRepresentadoLista: float
    percentualDesconto: float
    valor: float


class ShoppingList(TypedDict, total=False):
    id: int
    venderProdutoIndisponivel: bool
    preco: ListPrice
    itens: list[ListItem]


class FreightMode(TypedDict):
    idFreteModal: int
    nomeFreteModal: str


class PriceConverter(TypedDict, total=False):
    id: int
    formatoCadastroProduto: str
    unidadeMedidaPadrao: str
    fatorConversao: float
    precoConvertido: Prices


class ProductFields(TypedDict, total=False):
    idCategoria: int
    idMarca: int
    idProdutoLider: int
    adicionalNome: str
    venda: bool
    assinatura: bool
    servico: bool
    precos: Prices
    descricaoCurta: str
    descricao: str
    tabelaMedida: str
    video: str
    modalFrete: FreightMode
    dimensoes: Dimensions
    prazoProducao: int
    prazoFornecedor: int
    vendaSemEstoque: bool
    busca: str
    descricoesOpcionais: dict[str, str]
    descricaoSimples: str
    googleTitle: str
    googleLinkCanonical: str
    titleSocial: str
    descriptionSocial: str
    openGraphUrlImagem: str
    twitterUrlImagem: str
    googleDescription: str
    googleCondition: str
    googleAgeGroup: str
    googleGender: str
    ncm: str
    mpn: str
    ean: str
    exclusivo: bool
    categoriasAdicionais: list[int | str]
    landingPages: list[int | str]
    filtros: list[int | str]
    caracteristicas: dict[str, str] | list[object]
    aparecerSite: bool
    aparecerBusca: bool
    aparecerXml: bool
    sincronizarApi: bool
    sincronizarHub: bool
    conjunto: Bundle
    listaCompra: ShoppingList | bool
    conversorPreco: PriceConverter


class ProductInput(ProductFields, total=False):
    """Campos aceitos na criação ou atualização parcial."""

    nome: str
    sku: str
    ativo: bool
    codigoCategoria: str | int
    codigoMarca: str | int
    codigoCategoriasAdicionais: list[str]
    idAtributoUnico: int
    atributosSimples: list[AttributeInput]
    prazoProducaoTabela: dict[str, int]


class UniqueAttribute(TypedDict, total=False):
    id: int
    dataCriacao: str


class Product(ProductFields):
    id: int
    nome: str
    sku: str
    ativo: bool
    tipoProduto: str
    produtoLider: bool
    tipo: NotRequired[str]
    canais: list[SalesChannel]
    estoque: int
    armazens: list[Warehouse]
    tipoPrazoProducao: NotRequired[str]
    idPrazoProducao: NotRequired[int]
    quantidadeVendida: int
    url: str
    avaliacao: dict[str, float]
    atributoUnico: NotRequired[UniqueAttribute]
    atributosSimples: NotRequired[list[ProductAttribute]]
    produtosVinculados: list[int]
    selos: list[Badge]
    midias: Media
    dataCriacao: str
    dataAtualizacao: str
    dataAtualizacaoPainel: NotRequired[str]
    qrcode: NotRequired[str]


class ProductPage(TypedDict):
    produtos: list[Product]
    info: PaginationInfo


class ProductQueue(ProductPage):
    identificadoresFila: list[int | str]


class AttributePage(TypedDict):
    atributos: list[ProductAttribute]
    info: PaginationInfo


class ProductHierarchy(TypedDict):
    hierarquiaProdutos: list[Product]
