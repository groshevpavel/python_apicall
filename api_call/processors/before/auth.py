"""Prepare the authorization header."""

import inspect

from collections.abc import Awaitable, Callable

from ..._types import RequestSpec


__all__ = ["bearer"]


def bearer(
    provider: Callable[[], str | Awaitable[str]],
    /,
) -> Callable[[RequestSpec], Awaitable[RequestSpec]]:
    """
    Get a Bearer token once per call from a sync or async provider.
    """

    if not callable(provider):
        raise TypeError("Expected a callable token provider")

    async def authorize(request: RequestSpec) -> RequestSpec:
        """
        Set Bearer authentication and reject conflicting credentials.
        """

        if request.auth is not None or "authorization" in request.headers:
            raise ValueError("Conflicting authorization")

        value = provider()
        token = await value if inspect.isawaitable(value) else value
        if not isinstance(token, str) or not token or not token.isascii():
            raise ValueError("Invalid bearer token")

        for char in token:
            if ord(char) <= 32 or ord(char) == 127:
                raise ValueError("Invalid bearer token")

        request.headers["Authorization"] = f"Bearer {token}"

        return request

    return authorize
