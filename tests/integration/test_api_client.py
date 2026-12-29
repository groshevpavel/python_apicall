import httpx
import pytest

import apicall


def _public(name: str):
    value = getattr(apicall, name, None)
    assert value is not None, f"apicall.{name} is not public"
    return value


@pytest.mark.anyio
async def test_api_client_builds_api_calls_and_reuses_one_transport() -> None:
    ApiClient = _public("ApiClient")
    seen_urls: list[str] = []

    def transport(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        return httpx.Response(200, json={"report_id": 42}, request=request)

    client = ApiClient(
        client_name="reporting-api",
        base_url="https://example.test",
        transport=httpx.MockTransport(transport),
    )
    get_report = client.api_call(method="GET", path="/reports/{report_id}")

    response = await get_report(path_params={"report_id": 42})
    await get_report(path_params={"report_id": 42})

    assert client.client_name == "reporting-api"
    assert response.json() == {"report_id": 42}
    assert seen_urls == [
        "https://example.test/reports/42",
        "https://example.test/reports/42",
    ]

    await client.close()


@pytest.mark.anyio
async def test_api_call_does_not_close_its_api_client() -> None:
    ApiClient = _public("ApiClient")
    client = ApiClient(
        client_name="reporting-api",
        base_url="https://example.test",
        transport=httpx.MockTransport(lambda request: httpx.Response(200, request=request)),
    )
    get_report = client.api_call(path="/reports")

    async with get_report:
        pass

    assert not client.is_closed
    await client.close()


@pytest.mark.anyio
async def test_api_client_retries_transport_errors_with_bounded_policy() -> None:
    ApiClient = _public("ApiClient")
    RetryPolicy = _public("RetryPolicy")
    attempts = 0

    def transport(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise httpx.ConnectError("temporary failure", request=request)
        return httpx.Response(200, request=request)

    client = ApiClient(
        client_name="reporting-api",
        base_url="https://example.test",
        retry_policy=RetryPolicy(max_attempts=3, backoff_factor=0),
        transport=httpx.MockTransport(transport),
    )

    await client.api_call(path="/reports")()

    assert attempts == 3
    await client.close()


@pytest.mark.anyio
async def test_api_client_retries_retryable_status_for_get() -> None:
    ApiClient = _public("ApiClient")
    RetryPolicy = _public("RetryPolicy")
    attempts = 0

    def transport(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        status_code = 503 if attempts == 1 else 200
        return httpx.Response(status_code, request=request)

    client = ApiClient(
        client_name="reporting-api",
        base_url="https://example.test",
        retry_policy=RetryPolicy(max_attempts=2, backoff_factor=0),
        transport=httpx.MockTransport(transport),
    )

    response = await client.api_call(path="/reports")()

    assert response.status_code == 200
    assert attempts == 2
    await client.close()


@pytest.mark.anyio
async def test_api_client_does_not_retry_post_transport_errors_by_default() -> None:
    ApiClient = _public("ApiClient")
    RetryPolicy = _public("RetryPolicy")
    attempts = 0

    def transport(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        raise httpx.ConnectError("temporary failure", request=request)

    client = ApiClient(
        client_name="reporting-api",
        base_url="https://example.test",
        retry_policy=RetryPolicy(max_attempts=3, backoff_factor=0),
        transport=httpx.MockTransport(transport),
    )

    with pytest.raises(httpx.ConnectError):
        await client.api_call(method="POST", path="/reports")()

    assert attempts == 1
    await client.close()


@pytest.mark.anyio
async def test_closed_api_client_rejects_new_calls() -> None:
    ApiClient = _public("ApiClient")
    client = ApiClient(
        client_name="reporting-api",
        base_url="https://example.test",
        transport=httpx.MockTransport(lambda request: httpx.Response(200, request=request)),
    )
    await client.close()

    with pytest.raises(RuntimeError, match="closed"):
        await client.api_call(path="/reports")()
