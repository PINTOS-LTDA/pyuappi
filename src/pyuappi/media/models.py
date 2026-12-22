from typing import Literal, TypedDict


class _Fields(TypedDict, total=False):
    idAtributoSimples: int
    label: str
    ordem: int


class URLImage(_Fields):
    tipo: Literal["imagem"]
    url: str


class Base64Image(_Fields):
    tipo: Literal["imagem"]
    arquivoCodificado: str


MediaInput = URLImage | Base64Image


class MediaUpdate(_Fields):
    id: int


class MediaResult(TypedDict):
    id: int
    idProduto: int
    idAtributoSimples: int
    ordem: int
    label: str
    arquivo: str
    url: str
