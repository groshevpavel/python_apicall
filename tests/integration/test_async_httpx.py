import httpx
import pytest

from apicall import AsyncApiCall, AsyncHttpClient


@pytest.mark.anyio
async def test_client_auth_is_used_when_call_does_not_override_it() -> None:
    authorization: str | None = None

    def transport(request: httpx.Request) -> httpx.Response:
        nonlocal authorization
        authorization = request.headers.get("authorization")
        return httpx.Response(200, request=request)

    async with AsyncHttpClient(
        "https://example.test",
        login="user",
        password="secret",
        transport=httpx.MockTransport(transport),
    ) as client:
        await client.call()

    assert authorization == "Basic dXNlcjpzZWNyZXQ="


def test_async_client_rejects_synchronous_context_management() -> None:
    client = AsyncHttpClient("https://example.test")

    with pytest.raises(TypeError, match="async with"):
        with client:
            pass


@pytest.mark.anyio
async def test_async_processors_run_in_declared_order() -> None:
    events: list[str] = []

    def transport(request: httpx.Request) -> httpx.Response:
        events.append("request")
        return httpx.Response(200, request=request)

    async def first(params, handler):
        events.append("first_before")
        response = await handler(params)
        events.append("first_after")
        return response

    async def second(params, handler):
        events.append("second_before")
        response = await handler(params)
        events.append("second_after")
        return response

    async with AsyncHttpClient(
        "https://example.test",
        transport=httpx.MockTransport(transport),
    ) as client:
        api_call = AsyncApiCall(
            client,
            path="/reports",
            preprocessors=[first],
            postprocessors=[second],
        )
        await api_call()

    assert events == [
        "first_before",
        "second_before",
        "request",
        "second_after",
        "first_after",
    ]


@pytest.mark.anyio
async def test_path_parameters_are_available_for_repeated_handler_calls() -> None:
    urls: list[str] = []

    def transport(request: httpx.Request) -> httpx.Response:
        urls.append(str(request.url))
        return httpx.Response(200, request=request)

    async def call_twice(params, handler):
        await handler(params)
        return await handler(params)

    async with AsyncHttpClient(
        "https://example.test",
        transport=httpx.MockTransport(transport),
    ) as client:
        api_call = AsyncApiCall(
            client,
            path="/reports/{report_id}",
            preprocessors=[call_twice],
        )
        await api_call(path_params={"report_id": 42})

    assert urls == [
        "https://example.test/reports/42",
        "https://example.test/reports/42",
    ]


@pytest.mark.anyio
async def test_per_call_header_overrides_are_case_insensitive() -> None:
    authorization_values: list[str] = []

    def transport(request: httpx.Request) -> httpx.Response:
        authorization_values.extend(request.headers.get_list("authorization"))
        return httpx.Response(200, request=request)

    async with AsyncHttpClient(
        "https://example.test",
        transport=httpx.MockTransport(transport),
    ) as client:
        api_call = AsyncApiCall(client, path="/reports", headers={"Authorization": "base"})
        await api_call(headers={"authorization": "override"})

    assert authorization_values == ["override"]


@pytest.mark.anyio
async def test_data_and_json_conflict_is_a_value_error() -> None:
    async with AsyncHttpClient("https://example.test") as client:
        api_call = AsyncApiCall(client, path="/reports")

        with pytest.raises(ValueError, match="data.*json"):
            await api_call(data={"raw": "value"}, json={"report": 1})
