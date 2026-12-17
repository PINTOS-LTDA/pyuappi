import asyncio
import math
from typing import TypedDict, cast

import httpx

from ..errors import (
    APIError,
    AuthenticationError,
    InvalidResponseError,
    PermissionDeniedError,
    RateLimitError,
    RequestTimeoutError,
    TransportError,
)
from ._auth import Tokens
from ._limits import Limits, retry_delay
from .responses import json_object
from .routes import ROUTES


class AuthResponse(TypedDict):
    token: str


class UappiHTTP:
    """Share one client per credential pair on a single asyncio event loop."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        secret_key: str,
        timeout: float = 90,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        if not all(isinstance(k, str) and k.strip() for k in (api_key, secret_key)):
            raise ValueError("API credentials are required")
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be finite and positive")
        try:
            root = httpx.URL(base_url)
        except (httpx.InvalidURL, TypeError):
            raise ValueError("Invalid API root") from None
        if (
            root.scheme != "https"
            or not root.host
            or root.userinfo
            or "?" in str(root)
            or "#" in str(root)
        ):
            raise ValueError("Use an HTTPS API root without credentials, query or fragment")
        self._http = httpx.AsyncClient(
            base_url=str(root).rstrip("/") + "/",
            headers={
                "App-Token": "wapstore",
                "User-Agent": "pyuappi/0.1.0",
                "Accept": "application/json",
            },
            transport=transport,
            timeout=None,
            follow_redirects=False,
        )
        self._credentials = {"apiKey": api_key, "secretKey": secret_key}
        self._timeout = timeout
        self._limits = Limits()
        self._tokens = Tokens(self._issue)
        self._closed = False

    def check_open(self) -> None:
        if self._closed:
            raise RuntimeError("Client closed")

    async def aclose(self) -> None:
        if not self._closed:
            self._closed = True
            await self._tokens.close()
            await self._http.aclose()

    async def _send(
        self,
        operation: str,
        *,
        identifier: int | str | None = None,
        params: dict[str, str | int] | None = None,
        body: object = None,
        token: str | None = None,
    ) -> httpx.Response:
        self.check_open()
        route = ROUTES[operation]
        headers = {"Authorization": f"Bearer {token}"} if token is not None else None
        try:
            response = await self._http.request(
                route.method,
                route.url(identifier),
                params=params,
                json=body,
                headers=headers,
            )
        except httpx.TimeoutException:
            raise RequestTimeoutError(operation) from None
        except httpx.RequestError:
            raise TransportError(operation) from None

        status = response.status_code
        details = operation, status, response.headers.get("Request-Id")
        if status == 429:
            delay = retry_delay(response.headers.get("Retry-After"))
            wait = self._limits.pause(operation, delay)
            raise RateLimitError(*details, retry_after=wait)
        if status == 401:
            raise AuthenticationError(*details)
        if status == 403:
            raise PermissionDeniedError(*details)
        if status == 404:
            raise route.not_found(*details)
        if not response.is_success:
            raise APIError(*details)
        if status != route.status:
            raise InvalidResponseError(*details)
        return response

    async def _issue(self) -> str:
        try:
            async with asyncio.timeout(self._timeout):
                await self._limits.acquire("auth", self._limits.clock() + self._timeout)
                response = await self._send("auth", body=self._credentials)
                data = json_object(response, "auth")
                token = data.get("token")
                if not (
                    isinstance(token, str)
                    and token
                    and token.isascii()
                    and token.isprintable()
                    and " " not in token
                ):
                    raise InvalidResponseError("auth", 201, response.headers.get("Request-Id"))
                return cast(AuthResponse, data)["token"]
        except TimeoutError:
            raise RequestTimeoutError("auth") from None

    async def request(
        self,
        operation: str,
        *,
        identifier: int | str | None = None,
        params: dict[str, str | int] | None = None,
        body: object = None,
    ) -> httpx.Response:
        self.check_open()
        deadline = self._limits.clock() + self._timeout
        loop_deadline = asyncio.get_running_loop().time() + self._timeout
        renewed = retried = False
        try:
            async with asyncio.timeout_at(loop_deadline):
                while True:
                    try:
                        if self._tokens.needs_sign_in:
                            self._limits.check_deadline("auth", deadline)
                        await self._tokens.ensure_token()
                        await self._limits.acquire(operation, deadline)
                        # Another request may have invalidated the token while queued.
                        if self._tokens.current is None:
                            continue
                        version, token = self._tokens.current
                        return await self._send(
                            operation,
                            identifier=identifier,
                            params=params,
                            body=body,
                            token=token,
                        )
                    except AuthenticationError as error:
                        if error.operation == "auth":
                            raise
                        self._tokens.invalidate(version)
                        if renewed:
                            raise
                        renewed = True
                    except RateLimitError as error:
                        if (
                            error.status != 429
                            or retried
                            or self._limits.clock() + error.retry_after >= deadline
                        ):
                            raise
                        retried = True
        except TimeoutError:
            raise RequestTimeoutError(operation) from None
