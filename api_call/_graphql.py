"""Build GraphQL requests and validate responses over HTTP."""

from collections.abc import Callable, Mapping
from copy import deepcopy
from inspect import iscoroutine
from typing import NotRequired, Protocol, TypedDict, cast

import httpx

from . import _messages
from ._response import (
    ApiError,
    GraphQLIssue,
    GraphQLResult,
    JsonValue,
    decode_json,
)


_MEDIA_TYPE = "application/graphql-response+json"
GRAPHQL_HEADERS = {
    "Content-Type": "application/json",
    "Accept": f"{_MEDIA_TYPE}, application/json;q=0.9",
}


class PayloadProvider(Protocol):
    """
    A prepared GraphQL request supplied by an external builder.
    """

    @property
    def payload(self) -> Mapping[str, object]:
        """
        Return the document, optional operation name and variables together.
        """

        ...


class _Payload(TypedDict):
    """
    GraphQL payload before JSON validation of application values.
    """

    query: str
    operationName: NotRequired[str]
    variables: NotRequired[dict[str, object]]


def check_headers(
    headers: httpx.Headers,
    *,
    required: bool,
) -> None:
    """
    Check header overrides or the final set of request headers.
    """

    if not isinstance(headers, httpx.Headers):
        raise ValueError(_messages.INVALID_GRAPHQL_HEADERS)

    for name, expected in GRAPHQL_HEADERS.items():
        values = headers.get_list(key=name)
        if not values and not required:
            continue
        if len(values) != 1 or values[0].strip() != expected:
            raise ValueError(_messages.invalid_graphql_header(name=name))


def _builder_payload(
    build: Callable[..., PayloadProvider],
    fields: Mapping[str, object],
) -> _Payload:
    """
    Call the builder once and isolate its payload from processors.
    """

    request = build(**fields)
    if iscoroutine(object=request):
        request.close()
        raise ValueError(_messages.ASYNC_GRAPHQL_BUILDER)

    supplied = getattr(request, "payload", None)
    if not isinstance(supplied, Mapping):
        raise ValueError(_messages.INVALID_GRAPHQL_PAYLOAD)

    payload = dict(supplied)
    if payload.keys() - {"query", "operationName", "variables"}:
        raise ValueError(_messages.INVALID_GRAPHQL_PAYLOAD)

    query = payload.get("query")
    if not isinstance(query, str) or not query.strip():
        raise ValueError(_messages.INVALID_GRAPHQL_PAYLOAD)

    result = _Payload(query=query)
    if "operationName" in payload:
        name = payload["operationName"]
        if not isinstance(name, str) or not name.strip():
            raise ValueError(_messages.INVALID_GRAPHQL_PAYLOAD)
        result["operationName"] = name

    if "variables" in payload:
        variables = payload["variables"]
        if not isinstance(variables, Mapping):
            raise ValueError(_messages.INVALID_GRAPHQL_PAYLOAD)
        result["variables"] = deepcopy(x=dict(variables))

    return result


def make_payload(
    *,
    document: str | None,
    operation_name: str | None,
    build: Callable[..., PayloadProvider] | None,
    fields: Mapping[str, object] | None,
) -> _Payload:
    """
    Preserve operationName and distinguish empty from omitted variables.
    """

    if build is not None:
        return _builder_payload(
            build=build,
            fields=fields if fields is not None else {},
        )
    if document is None:
        raise ValueError(_messages.INVALID_GRAPHQL_PAYLOAD)

    payload = _Payload(query=document)
    if operation_name is not None:
        payload["operationName"] = operation_name
    if fields is not None:
        payload["variables"] = dict(fields)

    return payload


def _valid_issue(issue: JsonValue) -> bool:
    """
    Check GraphQL error fields independently of application rules.
    """

    if not isinstance(issue, dict) or not isinstance(issue.get("message"), str):
        return False
    if not isinstance(issue.get("extensions", {}), dict):
        return False

    path = issue.get("path", [])
    if not isinstance(path, list):
        return False

    for key in path:
        if not isinstance(key, str) and not (type(key) is int and key >= 0):
            return False

    locations = issue.get("locations", [])
    if not isinstance(locations, list):
        return False

    for location in locations:
        if not isinstance(location, dict):
            return False
        for key_name in ("line", "column"):
            index = location.get(key_name)
            if type(index) is not int or index < 1:
                return False

    return True


def _parse_envelope(response: httpx.Response) -> GraphQLResult:
    """
    Validate the envelope and retain any extra fields.
    """

    value = decode_json(
        content=response.content,
        response=response,
    )
    invalid = ApiError(
        kind="protocol",
        response=response,
    )
    if not isinstance(value, dict):
        raise invalid

    errors = value.get("errors", [])
    if not isinstance(errors, list) or ("errors" in value and not errors):
        raise invalid

    for issue in errors:
        if not _valid_issue(issue=issue):
            raise invalid

    data = value.get("data")
    if data is None:
        if not errors:
            raise invalid
    elif not isinstance(data, dict):
        raise invalid

    extensions = value.get("extensions")
    if not isinstance(extensions, dict) and "extensions" in value:
        raise invalid

    return GraphQLResult(
        response=response,
        envelope=value,
        data=data,
        errors=cast(list[GraphQLIssue], errors),
        extensions=extensions if isinstance(extensions, dict) else None,
    )


def parse_graphql(
    response: httpx.Response,
    /,
) -> GraphQLResult:
    """
    Parse HTTP error bodies only for the GraphQL response media type.
    """

    if response.is_success:
        return _parse_envelope(response=response)

    types = response.headers.get_list(key="content-type")
    media = types[0].partition(";")[0] if len(types) == 1 else ""
    result = None
    if media.strip().lower() == _MEDIA_TYPE:
        try:
            result = _parse_envelope(response=response)
        except ApiError:
            # Keep the HTTP failure primary. The response retains the body.
            pass

    raise ApiError(
        kind="http",
        response=response,
        result=result,
    )
