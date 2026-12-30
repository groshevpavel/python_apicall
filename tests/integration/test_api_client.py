import asyncio

import httpx
import pytest

from api_call import ApiClient, RetryPolicy


pytestmark = pytest.mark.anyio
URL = "https://example.test"


async def test_api_client_builds_api_calls_and_reuses_one_transport() -> None:
    """
    Два вызова операции сохраняют настройки и оставляют клиент открытым.
    """

    seen_urls: list[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        """
        Подтверждает выбор адреса на уровне HTTPX.
        """

        seen_urls.append(str(object=request.url))
        return httpx.Response(
            status_code=200,
            json={"report_id": 42},
        )

    client = ApiClient(
        client_name="reporting-api",
        base_url=URL,
        transport=httpx.MockTransport(handler=respond),
    )
    get_report = client.get(path="/reports/{report_id}")
    assert not seen_urls
    response = await get_report(report_id=42)
    assert not client.is_closed
    await get_report.path(report_id=42)
    assert client.client_name == "reporting-api"
    assert response.json() == {"report_id": 42}
    assert seen_urls == [f"{URL}/reports/42"] * 2

    await client.close()
    assert client.is_closed
    with pytest.raises(expected_exception=RuntimeError):
        client.get()
    with pytest.raises(expected_exception=RuntimeError):
        await get_report(report_id=42)


@pytest.mark.parametrize(
    argnames=("base_url", "expected"),
    argvalues=[
        ("http://EXAMPLE.test:80/api", "example.test"),
        ("https://EXAMPLE.test:443/", "example.test"),
        ("https://example.test:80/api", "example.test:80"),
        ("https://[::1]:8443/api", "[::1]:8443"),
    ],
)
async def test_default_client_name(
    base_url: str,
    expected: str,
) -> None:
    """
    Автоматическое имя описывает хост и нестандартный порт.
    """

    async with ApiClient(base_url=base_url) as client:
        assert client.client_name == expected

    with pytest.raises(expected_exception=ValueError):
        ApiClient(
            base_url=base_url,
            client_name="  ",
        )


async def test_same_client_name_keeps_origins_separate() -> None:
    """
    Совпадение диагностических имён не объединяет авторизацию.
    """

    def echo(request: httpx.Request) -> httpx.Response:
        """
        Отражает префикс и маркер авторизации.
        """

        return httpx.Response(
            status_code=200,
            text=f"{request.url.path} {request.headers['Authorization']}",
        )

    async with (
        ApiClient(
            base_url=f"{URL}/a",
            headers={"Authorization": "first"},
            transport=httpx.MockTransport(handler=echo),
        ) as first,
        ApiClient(
            base_url=f"{URL}/b",
            headers={"Authorization": "second"},
            transport=httpx.MockTransport(handler=echo),
        ) as second,
    ):
        assert first.client_name == second.client_name
        left, right = await asyncio.gather(first.get()(), second.get()())
        assert left.text == "/a first"
        assert right.text == "/b second"


async def test_api_client_retries_transport_errors_with_bounded_policy() -> (
    None
):
    """
    Для GET две временные ошибки укладываются в три попытки.
    """

    attempts = 0

    def respond(request: httpx.Request) -> httpx.Response:
        """
        Отвечает только на третью попытку.
        """

        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise httpx.ConnectError(
                message="temporary failure",
                request=request,
            )
        return httpx.Response(status_code=200)

    async with ApiClient(
        base_url=URL,
        retry=RetryPolicy(
            max_attempts=3,
            backoff_factor=0,
        ),
        transport=httpx.MockTransport(handler=respond),
    ) as client:
        response = await client.get(path="/reports")()
        assert response.status_code == 200
        assert attempts == 3


async def test_api_client_does_not_retry_post_transport_errors() -> None:
    """
    Общий лимит GET не дублирует POST при ошибке соединения.
    """

    attempts = 0

    def fail(request: httpx.Request) -> httpx.Response:
        """
        Возвращает исходный отказ транспорта.
        """

        nonlocal attempts
        attempts += 1
        raise httpx.ConnectError(
            message="temporary failure",
            request=request,
        )

    async with ApiClient(
        base_url=URL,
        retry=RetryPolicy(max_attempts=3),
        transport=httpx.MockTransport(handler=fail),
    ) as client:
        with pytest.raises(expected_exception=httpx.ConnectError):
            await client.post(path="/reports")()
        assert attempts == 1
