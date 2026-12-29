"""Process GraphQL results."""

from ..._response import GraphQLData, GraphQLResult


__all__ = ["require_data"]


def require_data(
    result: GraphQLResult,
    /,
) -> GraphQLData:
    """
    Return the complete data object or raise on any GraphQL errors.

    This also rejects partial results. Use the exception's `result`
    attribute to inspect any data returned alongside errors.
    """

    return result.require_data()
