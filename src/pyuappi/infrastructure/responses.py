"""Decode JSON without exposing response bodies in errors."""

import httpx

from ..errors import InvalidResponseError
from .routes import ROUTES


def _json(response: httpx.Response) -> object:
    try:
        return response.json()
    except ValueError:
        return None


def json_list(response: httpx.Response, operation: str) -> list[dict[str, object]]:
    data = _json(response)
    if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
        raise InvalidResponseError(
            operation, response.status_code, response.headers.get("Request-Id")
        )
    return data


def json_object(response: httpx.Response, operation: str) -> dict[str, object]:
    data = _json(response)
    if not isinstance(data, dict):
        raise InvalidResponseError(
            operation, response.status_code, response.headers.get("Request-Id")
        )
    return data


def json_collection(
    response: httpx.Response, operation: str, *, paginated: bool = True, alias: str | None = None
) -> dict[str, object]:
    data = json_object(response, operation)
    key = ROUTES[operation].collection
    if key is None:
        raise ValueError(f"{operation} is not a collection")
    if alias and key not in data:
        key = alias
    items = data.get(key)
    if (
        not isinstance(items, list)
        or not all(isinstance(item, dict) for item in items)
        or (paginated and not isinstance(data.get("info"), dict))
    ):
        raise InvalidResponseError(
            operation, response.status_code, response.headers.get("Request-Id")
        )
    return data
