"""Data types shared by operations and the transport."""

from collections.abc import AsyncIterable, Mapping
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import TypeAlias

import httpx


class Unset(Enum):
    """
    Distinguish an omitted value from an explicit override or JSON null.
    """

    VALUE = auto()


UNSET = Unset.VALUE
Auth: TypeAlias = tuple[str, str] | None
Timeout: TypeAlias = float | httpx.Timeout
HeaderInput: TypeAlias = Mapping[str, str] | httpx.Headers
Content: TypeAlias = bytes | str | AsyncIterable[bytes]


@dataclass(
    slots=True,
    kw_only=True,
    repr=False,
)
class RequestSpec:
    """
    Request data available to preprocessors for one call.

    The path already contains encoded path segments. You can update headers
    and REST fields before sending the request. The operation fixes the HTTP
    method, path and protocol.
    """

    method: str
    path: str
    headers: httpx.Headers
    is_graphql: bool = False
    auth: Auth = None
    timeout: Timeout = 60.0
    params: dict[str, object] = field(default_factory=dict)
    json: object = UNSET
    data: dict[str, object] | None = None
    files: dict[str, object] | None = None
    content: Content | None = None
