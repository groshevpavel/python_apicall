"""Transform the final REST response or GraphQL result."""

from . import graphql
from .http import json, pick, raise_for_status
from .pydantic import as_model


__all__ = ["as_model", "graphql", "json", "pick", "raise_for_status"]
