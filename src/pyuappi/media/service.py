import re
from binascii import a2b_base64
from collections.abc import Sequence
from typing import Protocol, TypeVar, cast
from urllib.parse import urlsplit

from ..products.service import _id, _identifier
from .models import MediaInput, MediaResult, MediaUpdate


class MediaGateway(Protocol):
    async def execute(
        self, action: str, identifier: int | str | None = None, *, body: object
    ) -> list[dict[str, object]] | None: ...


T = TypeVar("T", MediaInput, MediaUpdate)


def _batch(items: Sequence[T], limit: int) -> list[T]:
    if not isinstance(items, Sequence) or not 1 <= len(items) <= limit:
        raise ValueError(f"Expected 1 to {limit} media items")
    batch = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Expected a media object")
        # The caller may mutate the original during authentication or quota waits.
        snapshot = item.copy()
        attribute = snapshot.get("idAtributoSimples", 0)
        if type(attribute) is not int or attribute < 0:
            raise ValueError("Invalid idAtributoSimples")
        batch.append(snapshot)
    return batch


def _valid_host(host: str) -> bool:
    if ":" in host:
        return True  # urlsplit validates bracketed IPv6 literals.
    name = host.encode("idna").removesuffix(b".")
    return len(name) <= 253 and all(
        re.fullmatch(rb"[a-zA-Z0-9](?:[a-zA-Z0-9-]*[a-zA-Z0-9])?", label)
        for label in name.split(b".")
    )


def _validate_image(item: MediaInput) -> None:
    if item.get("tipo") != "imagem":
        raise ValueError("Expected an image")
    if ("url" in item) == ("arquivoCodificado" in item):
        raise ValueError("Expected exactly one of url or arquivoCodificado")
    if "url" in item:
        url = item.get("url")
        if not isinstance(url, str) or not url.isprintable() or any(c.isspace() for c in url):
            raise ValueError("Invalid image URL")
        try:
            parsed = urlsplit(url)
            if parsed.port == 0 or not parsed.hostname or not _valid_host(parsed.hostname):
                raise ValueError
        except ValueError:
            raise ValueError("Invalid image URL") from None
        if parsed.scheme not in ("http", "https"):
            raise ValueError("Invalid image URL")
    else:
        data = item.get("arquivoCodificado")
        if not isinstance(data, str) or not data:
            raise ValueError("Expected a Base64 image")
        a2b_base64(data, strict_mode=True)


class Media:
    def __init__(self, gateway: MediaGateway):
        self._gateway = gateway

    async def create(self, identifier: int | str, items: Sequence[MediaInput]) -> list[MediaResult]:
        images = _batch(items, 10)
        for image in images:
            _validate_image(image)
        result = await self._gateway.execute(
            "create", _identifier(identifier), body={"midias": images}
        )
        return cast(list[MediaResult], result)

    async def update(
        self, identifier: int | str, items: Sequence[MediaUpdate]
    ) -> list[MediaResult]:
        changes = _batch(items, 5)
        for item in changes:
            if item.keys() - {"id", "ordem", "label", "idAtributoSimples"}:
                raise ValueError("Invalid media update")
            _id(item.get("id", 0))
        result = await self._gateway.execute(
            "update", _identifier(identifier), body={"midias": changes}
        )
        return cast(list[MediaResult], result)

    async def delete(self, ids: Sequence[int]) -> None:
        if (
            not isinstance(ids, Sequence)
            or isinstance(ids, (str, bytes, bytearray, memoryview))
            or not ids
        ):
            raise ValueError("Expected a nonempty sequence of media IDs")
        await self._gateway.execute("delete", body={"midias": [_id(value) for value in ids]})
