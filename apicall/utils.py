from collections.abc import Mapping
from typing import Any


def strip_none(**values: Any) -> dict[str, Any]:
    """Return keyword arguments whose values are not ``None``."""

    return {key: value for key, value in values.items() if value is not None}


def compose_url(base_url: str, path: str = "") -> str:
    """Join a base URL and a request path without duplicating slashes."""

    if not path:
        return base_url

    if path.startswith(("http://", "https://")):
        return path

    return f"{base_url.rstrip('/')}/{path.lstrip('/')}"


def merge_headers(
    base_headers: Mapping[str, str | int] | None,
    override_headers: Mapping[str, str | int] | None,
) -> dict[str, str | int]:
    """Merge HTTP headers using case-insensitive replacement semantics."""

    merged: dict[str, str | int] = {}
    header_names: dict[str, str] = {}

    for headers in (base_headers, override_headers):
        if headers is None:
            continue
        for name, value in headers.items():
            normalized_name = name.lower()
            previous_name = header_names.get(normalized_name)
            if previous_name is not None:
                del merged[previous_name]
            merged[name] = value
            header_names[normalized_name] = name

    return merged
