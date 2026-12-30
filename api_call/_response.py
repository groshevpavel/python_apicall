"""Response types, exceptions and strict JSON handling."""

import json
import math

from dataclasses import dataclass
from typing import Literal, Never, NotRequired, TypeAlias, TypedDict, cast

import httpx

from . import _messages


JsonValue: TypeAlias = (
    str | int | float | bool | None | list["JsonValue"] | dict[str, "JsonValue"]
)
GraphQLData: TypeAlias = dict[str, JsonValue]
ErrorKind: TypeAlias = Literal["http", "decode", "protocol", "graphql"]


class _Location(TypedDict):
    """
    A one-based location in a GraphQL document.
    """

    line: int
    column: int


class GraphQLIssue(TypedDict):
    """
    Standard GraphQL error fields. Servers may include additional fields.
    """

    message: str
    path: NotRequired[list[str | int]]
    locations: NotRequired[list[_Location]]
    extensions: NotRequired[GraphQLData]


@dataclass(
    frozen=True,
    slots=True,
    repr=False,
)
class GraphQLResult:
    """
    A validated GraphQL envelope with the original HTTP response.

    Inspect `data` and `errors` together for partial results. The full
    response object is available as `envelope`, including extensions and any
    extra fields.
    """

    response: httpx.Response
    envelope: GraphQLData
    data: GraphQLData | None
    errors: list[GraphQLIssue]
    extensions: GraphQLData | None

    def require_data(self) -> GraphQLData:
        """
        Return the full data object, including an empty mapping.

        Raise `GraphQLError` if the server reported any errors or data is
        unavailable. This check is local and never sends another request.
        """

        if self.errors or self.data is None:
            raise GraphQLError(result=self)

        return self.data


class ApiError(Exception):
    """
    An HTTP, decoding, protocol or GraphQL failure.

    Use `kind` to distinguish failures. The original HTTP response is
    available as `response`, or None when decoding a string or bytes
    directly. A validated GraphQL result may also be available as `result`.
    """

    def __init__(
        self,
        *,
        kind: ErrorKind,
        response: httpx.Response | None,
        result: GraphQLResult | None = None,
    ) -> None:
        """
        Include only the error category in the exception message.
        """

        super().__init__(kind)
        self.kind = kind
        self.response = response
        self.result = result


class GraphQLError(ApiError):
    """
    A strict GraphQL data check failed.

    Inspect `result` for the original errors, partial data and extensions.
    """

    result: GraphQLResult
    response: httpx.Response

    def __init__(
        self,
        *,
        result: GraphQLResult,
    ) -> None:
        """
        Attach the existing response and result to the exception.
        """

        super().__init__(
            kind="graphql",
            response=result.response,
            result=result,
        )


def _check_json(value: object) -> None:
    """
    Reject implicit conversions of tuples and non-string object keys.
    """

    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValueError(_messages.INVALID_JSON)
            _check_json(value=item)
    elif isinstance(value, list):
        for item in value:
            _check_json(value=item)
    elif not isinstance(value, str | int | float | None):
        raise ValueError(_messages.INVALID_JSON)


def encode_json(
    value: object,
    /,
) -> bytes:
    """
    Encode a replayable JSON body and reject non-finite numbers.
    """

    try:
        _check_json(value=value)
        return json.dumps(
            obj=value,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode()
    except (ValueError, TypeError, RecursionError, OverflowError):
        raise ValueError(_messages.INVALID_JSON) from None


def _invalid_constant(_token: str) -> Never:
    """
    Reject NaN and infinity even when the JSON decoder accepts them.
    """

    raise ValueError(_messages.INVALID_JSON)


def _finite_number(token: str) -> float:
    """
    Reject overflow when parsing exponential notation as a float.
    """

    value = float(token)
    if not math.isfinite(value):
        raise ValueError(_messages.INVALID_JSON)

    return value


def decode_json(
    content: str | bytes,
    *,
    response: httpx.Response | None = None,
) -> JsonValue:
    """
    Decode JSON without exposing the original content in error messages.
    """

    try:
        parsed = json.loads(
            s=content,
            parse_constant=_invalid_constant,
            parse_float=_finite_number,
        )
    except (ValueError, RecursionError, OverflowError):
        raise ApiError(
            kind="decode",
            response=response,
        ) from None

    return cast(JsonValue, parsed)
