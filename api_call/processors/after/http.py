"""HTTP status checks, JSON decoding and field selection."""

from collections.abc import Callable, Mapping

import httpx

from ... import _messages
from ..._response import ApiError, JsonValue, decode_json


__all__ = ["json", "pick", "raise_for_status"]


def raise_for_status(
    response: httpx.Response,
    /,
) -> httpx.Response:
    """
    Return a successful 2xx response or raise ApiError with the response.
    """

    if not response.is_success:
        raise ApiError(
            kind="http",
            response=response,
        )

    return response


def json(
    value: httpx.Response | str | bytes,
    /,
) -> JsonValue:
    """
    Check HTTP status and decode a response, JSON string or bytes.

    Successful HEAD requests, HTTP 204 and 205, and JSON null yield None.
    """

    if not isinstance(value, httpx.Response):
        return decode_json(content=value)

    response = raise_for_status(value)
    if response.status_code in (204, 205):
        return None

    try:
        method = response.request.method
    except RuntimeError:
        # A user-created response may have no associated request.
        method = None

    if method == "HEAD":
        return None

    return decode_json(
        content=response.content,
        response=response,
    )


def pick(
    name: str,
    /,
) -> Callable[[object], object]:
    """
    Select a field from a mapping, preserving explicit null values.
    """

    def select(value: object) -> object:
        """
        Distinguish a missing key from an unsupported container.
        """

        if not isinstance(value, Mapping):
            raise TypeError(_messages.EXPECTED_FIELD_MAPPING)
        if name not in value:
            raise KeyError(_messages.MISSING_FIELD)

        return value[name]

    return select
