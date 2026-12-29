"""Доступность согласованного внешнего интерфейса."""

from typing import get_type_hints

import api_call


def test_public_api() -> None:
    """
    Проверяет реэкспорты, включая обработку ошибок и типизацию операций.
    """

    expected = {
        "ApiClient",
        "ApiCall",
        "ApiError",
        "RequestSpec",
        "PendingCall",
        "GraphQLCall",
        "GraphQLData",
        "GraphQLResult",
        "GraphQLError",
        "JsonValue",
        "RetryPolicy",
        "__version__",
        "processors",
        "preprocessors",
        "postprocessors",
    }
    assert set(api_call.__all__) == expected
    for name in api_call.__all__:
        assert hasattr(api_call, name)
    for name in (
        "pre",
        "post",
        "BaseApiCall",
        "AsyncApiCall",
        "HttpClient",
        "AsyncHttpClient",
    ):
        assert not hasattr(api_call, name)
    assert not hasattr(api_call.ApiClient, "api_call")
    assert not hasattr(api_call.ApiClient, "call")


def test_api_error_graphql_result_annotation() -> None:
    """
    Проверяет доступность типа результата API-ошибки во время исполнения.
    """

    hints = get_type_hints(obj=api_call.ApiError.__init__)
    assert hints["result"] == api_call.GraphQLResult | None
