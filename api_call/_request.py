"""Validate the processed request before sending it through HTTPX."""

import io
import math

from collections.abc import AsyncIterable, Mapping
from typing import IO, TypeAlias, cast

import httpx

from ._response import encode_json
from ._types import UNSET, RequestSpec
from .utils import copy_timeout, sanitize_headers, target_url


_Scalar: TypeAlias = str | int | float | bool
_Part: TypeAlias = IO[bytes] | bytes | str
_File: TypeAlias = (
    _Part
    | tuple[str | None, _Part]
    | tuple[str | None, _Part, str | None]
    | tuple[str | None, _Part, str | None, Mapping[str, str]]
)


def _query(
    params: Mapping[str, object],
) -> httpx.QueryParams:
    """
    Encode query parameters without silently dropping keys or values.
    """

    pairs: list[tuple[str, _Scalar]] = []
    for key, value in params.items():
        values = value if isinstance(value, list) else [value]
        if not isinstance(key, str) or not values:
            raise ValueError("Invalid query parameter")
        for item in values:
            if not isinstance(item, str | int | float) or (
                isinstance(item, float) and not math.isfinite(item)
            ):
                raise ValueError("Invalid query value")
            pairs.append((key, item))

    return httpx.QueryParams(tuple(pairs))


def _validate_form(fields: dict[str, object]) -> None:
    """
    Allow scalar and repeated form values without coercing objects.
    """

    for key, value in fields.items():
        if not isinstance(key, str):
            raise ValueError("Invalid form field")
        values = value if isinstance(value, list | tuple) else (value,)
        if not values:
            raise ValueError("Empty form field sequence")
        for item in values:
            if not isinstance(item, str | int | float):
                raise ValueError("Invalid form value")
            if isinstance(item, float) and not math.isfinite(item):
                raise ValueError("Invalid form number")


def _files(
    parts: dict[str, object] | None,
) -> Mapping[str, _File] | None:
    """
    Validate multipart data without reading or closing caller-owned files.
    """

    if parts is None:
        return None
    if not parts:
        raise ValueError("Expected at least one file")

    for field, part in parts.items():
        if not isinstance(field, str):
            raise TypeError("Invalid file field")
        if isinstance(part, tuple):
            if not 2 <= len(part) <= 4:
                raise ValueError("Invalid file tuple")
            name, content = part[:2]
            if name is not None and not isinstance(name, str):
                raise TypeError("Expected a filename")
            if len(part) > 2 and part[2] is not None:
                if not isinstance(part[2], str):
                    raise TypeError("Expected a media type")
                sanitize_headers({"Content-Type": part[2]})
            if len(part) == 4:
                sanitize_headers(part[3])
        else:
            content = part
        if isinstance(content, io.TextIOBase) or not (
            isinstance(content, bytes | str)
            or callable(getattr(content, "read", None))
        ):
            raise TypeError("Expected a binary file or bytes")

    return cast(Mapping[str, _File], parts)


def prepare_request(
    session: httpx.AsyncClient,
    base: httpx.URL,
    spec: RequestSpec,
) -> httpx.Request:
    """
    Build the request and preserve the distinction between no body and null.
    """

    headers = sanitize_headers(spec.headers)
    if spec.auth is not None:
        if (
            not isinstance(spec.auth, tuple)
            or len(spec.auth) != 2
            or not isinstance(spec.auth[0], str)
            or not isinstance(spec.auth[1], str)
        ):
            raise TypeError("Expected a username and password pair")
        if "authorization" in headers:
            raise ValueError("Conflicting authorization")

    channels = (
        spec.json is not UNSET,
        spec.content is not None,
        spec.data is not None or spec.files is not None,
    )
    if sum(channels) > 1:
        raise ValueError("Conflicting request bodies")

    if spec.data is not None:
        _validate_form(fields=spec.data)

    content = spec.content
    if content is not None and not isinstance(
        content, str | bytes | AsyncIterable
    ):
        raise TypeError("Expected text, bytes or an async byte stream")

    if spec.json is not UNSET:
        content = encode_json(spec.json)
        headers.setdefault("Content-Type", "application/json")

    return session.build_request(
        method=spec.method,
        url=target_url(base, spec.path),
        params=_query(params=spec.params),
        headers=headers,
        timeout=copy_timeout(spec.timeout),
        data=spec.data,
        files=_files(parts=spec.files),
        content=content,
    )
