"""Validate response data with Pydantic."""

from collections.abc import Callable
from typing import TypeVar

import httpx

from pydantic import TypeAdapter

from .http import json


__all__ = ["as_model"]
_T = TypeVar("_T")


def as_model(
    target: type[_T] | TypeAdapter[_T],
    /,
) -> Callable[[object], _T]:
    """
    Build a reusable processor for a Python type or Pydantic TypeAdapter.

    HTTP responses go through the status check and JSON decoder first. Other
    values go directly to `validate_python`. Use the JSON processor first
    when starting from raw JSON text or bytes.
    """

    adapter = (
        target if isinstance(target, TypeAdapter) else TypeAdapter(type=target)
    )

    def validate(value: object) -> _T:
        """
        Validate decoded values without coercing strings to JSON documents.
        """

        if isinstance(value, httpx.Response):
            value = json(value)

        return adapter.validate_python(value)

    return validate
