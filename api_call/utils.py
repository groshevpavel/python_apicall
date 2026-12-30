"""Validate service URLs and HTTP request options."""

import math
import re

from collections.abc import Mapping
from urllib.parse import quote, unquote, urlsplit

import httpx

from . import _messages
from ._types import HeaderInput, Timeout


_FIELD = re.compile(pattern=r"\{([a-zA-Z_]\w*)\}")
_SCHEME = re.compile(pattern=r"^[A-Za-z][A-Za-z0-9+.-]*:")
_CONTROL = re.compile(pattern=r"[\x00-\x1f\x7f]")
_HEADER = re.compile(pattern=r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")


def _check_path(
    path: str,
    *,
    rendered: bool = False,
) -> None:
    """
    Prevent origin changes and path traversal through encoded dots.
    """

    if "?" in path or "#" in path or path != path.strip():
        raise ValueError(_messages.INVALID_PATH)

    # The template was checked before substitution. In /{id},
    # a value of "/a" encodes the slash as part of the ID.
    for level in range(8):
        if (level == 0 or not rendered) and (
            _SCHEME.match(string=path.lstrip()) or path.startswith("//")
        ):
            raise ValueError(_messages.UNSAFE_PATH)
        if (
            _CONTROL.search(string=path)
            or "\\" in path
            or not {".", ".."}.isdisjoint(path.split(sep="/"))
        ):
            raise ValueError(_messages.UNSAFE_PATH)

        decoded = unquote(string=path)
        if decoded == path:
            return
        path = decoded

    raise ValueError(_messages.EXCESSIVE_URL_ENCODING)


def base_info(
    base_url: str,
    /,
) -> tuple[httpx.URL, str]:
    """
    Validate the raw URL and derive a client name for diagnostics.
    """

    try:
        split = urlsplit(url=base_url)
        if (
            not split.hostname
            or split.scheme not in ("http", "https")
            or split.port == 0
            or split.netloc.endswith(":")
            or "@" in split.netloc
            or "%" in split.netloc
            or "\\" in base_url
            or "?" in base_url
            or "#" in base_url
            or "{" in base_url
            or "}" in base_url
            or _CONTROL.search(string=base_url)
            or re.search(
                pattern=r"\s",
                string=base_url,
            )
        ):
            raise ValueError
        _check_path(path=split.path)
        url = httpx.URL(url=base_url)
        if not url.host:
            raise ValueError
    except (ValueError, UnicodeError, httpx.InvalidURL):
        raise ValueError(_messages.INVALID_BASE_URL) from None

    return url, url.netloc.decode(encoding="ascii").lower()


def path_fields(path: str, /) -> frozenset[str]:
    """
    Validate the static path and collect its placeholder names.
    """

    if not isinstance(path, str):
        raise TypeError(_messages.EXPECTED_PATH_STRING)

    _check_path(path=path)
    literal = _FIELD.sub(
        repl="x",
        string=path,
    )
    if "{" in literal or "}" in literal:
        raise ValueError(_messages.INVALID_PLACEHOLDER)

    return frozenset(_FIELD.findall(string=path))


def _segment(value: object) -> str:
    """
    Encode an identifier as one path segment, including embedded slashes.
    """

    if isinstance(value, bool) or not isinstance(value, str | int):
        raise TypeError(_messages.INVALID_PATH_VALUE_TYPE)
    if str(object=value) in ("", ".", ".."):
        raise ValueError(_messages.INVALID_PATH_VALUE)

    return quote(
        string=str(object=value),
        safe="",
    )


def render_path(
    path: str,
    values: Mapping[str, object],
    /,
) -> str:
    """
    Require an exact match between supplied and declared path fields.
    """

    if values.keys() != path_fields(path):
        raise ValueError(_messages.PATH_PARAMETER_MISMATCH)

    return _FIELD.sub(
        repl=lambda match: _segment(value=values[match[1]]),
        string=path,
    )


def target_url(
    base: httpx.URL,
    path: str,
    /,
) -> httpx.URL:
    """
    Append the path while keeping the base URL prefix.
    """

    if not path:
        return base

    _check_path(
        path=path,
        rendered=True,
    )
    prefix = base.raw_path.decode(encoding="ascii").rstrip("/")
    target = base.copy_with(path=f"{prefix}/{path.removeprefix('/')}")
    if (
        target.scheme != base.scheme
        or target.netloc != base.netloc
        or not target.raw_path.startswith(f"{prefix}/".encode())
    ):
        raise ValueError(_messages.PATH_OUTSIDE_BASE_URL)

    return target


def sanitize_headers(
    headers: HeaderInput | None,
    /,
) -> httpx.Headers:
    """
    Validate header names and case-insensitive uniqueness before merging.
    """

    try:
        result = httpx.Headers(headers=headers)
    except (UnicodeError, AttributeError, TypeError):
        raise ValueError(_messages.INVALID_HEADERS) from None

    if len(result.multi_items()) != len(set(result.keys())):
        raise ValueError(_messages.DUPLICATE_HEADERS)

    for name, value in result.multi_items():
        if not _HEADER.fullmatch(string=name) or name in {
            "host",
            "transfer-encoding",
            "content-length",
        }:
            raise ValueError(_messages.INVALID_HEADER_NAME)
        if _CONTROL.search(string=value):
            raise ValueError(_messages.INVALID_HEADER_VALUE)

    return result


def copy_timeout(value: Timeout, /) -> Timeout:
    """
    Validate and copy finite positive timeouts for each HTTPX phase.
    """

    phases = (
        value.as_dict().values()
        if isinstance(value, httpx.Timeout)
        else (value,)
    )
    for seconds in phases:
        if (
            isinstance(seconds, bool)
            or not isinstance(seconds, int | float)
            or not math.isfinite(seconds)
            or seconds <= 0
        ):
            raise ValueError(_messages.INVALID_TIMEOUT)

    return (
        httpx.Timeout(timeout=value)
        if isinstance(value, httpx.Timeout)
        else value
    )
