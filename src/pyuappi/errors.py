"""Public errors never include request bodies, credentials or URLs."""


class UappiError(Exception):
    def __init__(self, operation: str, status: int | None = None, request_id: str | None = None):
        self.operation = operation
        self.status = status
        self.request_id = request_id
        message = f"{type(self).__name__} ({operation})"
        if status is not None:
            message += f" HTTP {status}"
        super().__init__(message)


class AuthenticationError(UappiError):
    pass


class RateLimitError(UappiError):
    def __init__(
        self,
        operation: str,
        status: int | None = None,
        request_id: str | None = None,
        *,
        retry_after: float,
    ):
        self.retry_after = retry_after
        super().__init__(operation, status, request_id)


class BrandNotFoundError(UappiError):
    pass


class CategoryNotFoundError(UappiError):
    pass


class ProductNotFoundError(UappiError):
    pass


class WarehouseNotFoundError(UappiError):
    pass


class PermissionDeniedError(UappiError):
    pass


class RequestTimeoutError(UappiError):
    pass


class TransportError(UappiError):
    pass


class InvalidResponseError(UappiError):
    pass


class APIError(UappiError):
    pass
