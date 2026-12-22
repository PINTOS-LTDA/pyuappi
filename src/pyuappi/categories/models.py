from typing import Literal, NotRequired, TypedDict

from ..pagination import PaginationInfo


class Category(TypedDict):
    id: int
    codigo: str
    nome: str
    titulo: str
    tipo: str
    descricao: str
    descricaoLonga: str
    palavrasBusca: NotRequired[list[str]]
    ativo: bool
    titleSocial: str
    descricaoSocial: str
    urlImagemOpenGraph: str
    urlImagemTwitter: str
    linkCanonical: str
    googleDescription: str
    idCategoriaPai: int
    url: str
    canaisVenda: NotRequired[list[int]]


class CategoryBatchResult(TypedDict):
    categorias: list[Category]


class CategoryPage(CategoryBatchResult):
    info: PaginationInfo


class _Fields(TypedDict, total=False):
    codigo: str
    tipo: Literal["padrao", "compatibilidade"]
    palavrasBusca: str
    titleSocial: str
    descricaoSocial: str
    urlImagemOpenGraph: str
    urlImagemTwitter: str
    linkCanonical: str
    googleDescription: str
    canaisVenda: list[int]


class CategoryInput(_Fields):
    nome: str
    titulo: str
    descricao: str
    descricaoLonga: str
    ativo: bool
    idCategoriaPai: NotRequired[int]
    codigoCategoriaPai: NotRequired[str]


class CategoryUpdate(_Fields, total=False):
    nome: str
    titulo: str
    descricao: str
    descricaoLonga: str
    ativo: bool
    idCategoriaPai: int


class CategoryBatchUpdate(CategoryUpdate):
    identificador: Literal["id", "codigo"]
    id: NotRequired[int]
