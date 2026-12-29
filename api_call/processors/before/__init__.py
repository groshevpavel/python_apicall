"""Prepare REST or GraphQL requests before the first attempt."""

from .auth import bearer
from .headers import headers, request_id


__all__ = ["bearer", "headers", "request_id"]
