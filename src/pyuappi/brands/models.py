from typing import NotRequired, TypedDict

from ..pagination import PaginationInfo


class Brand(TypedDict):
    id: int
    codigo: str
    nome: str
    titulo: str
    descricao: str
    descricaoLonga: str
    titleSocial: str
    descricaoSocial: str
    urlImagemOpenGraph: str
    urlImagemTwitter: str
    linkCanonical: str
    googleDescription: str
    logo: str
    ativo: bool
    dataCadastro: str
    canaisVenda: NotRequired[dict[str, object]]


class BrandPage(TypedDict):
    marcas: list[Brand]
    info: PaginationInfo
