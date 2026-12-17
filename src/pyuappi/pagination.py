from typing import NotRequired, TypedDict


class PaginationInfo(TypedDict):
    prev: str
    self: str
    next: str
    offset: int
    limit: int
    exibindo: int
    total: int
    filtros: NotRequired[dict[str, object] | list[object]]


def validate_limit(limit: int) -> int:
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("limit must be an integer between 1 and 100")
    return limit


def validate_page(offset: int, limit: int) -> None:
    if type(offset) is not int or offset < 0:
        raise ValueError("offset must be a nonnegative integer")
    validate_limit(limit)
