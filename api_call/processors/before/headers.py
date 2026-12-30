"""Default headers and request identifiers."""

from collections.abc import Callable
from uuid import uuid4

from ..._graphql import check_headers
from ..._types import HeaderInput, RequestSpec
from ...utils import sanitize_headers


__all__ = ["headers", "request_id"]


def headers(
    values: HeaderInput,
    /,
) -> Callable[[RequestSpec], RequestSpec]:
    """
    Snapshot default headers and fill only missing values.
    """

    defaults = sanitize_headers(values)

    def apply(request: RequestSpec) -> RequestSpec:
        """
        Preserve explicit header values regardless of case.
        """

        if request.is_graphql:
            check_headers(
                headers=defaults,
                required=False,
            )

        for name, value in defaults.items():
            request.headers.setdefault(name, value)

        return request

    return apply


def request_id(request: RequestSpec) -> RequestSpec:
    """
    Set one request ID for all attempts unless the caller supplied one.
    """

    if "X-Request-ID" not in request.headers:
        request.headers["X-Request-ID"] = str(object=uuid4())

    return request
