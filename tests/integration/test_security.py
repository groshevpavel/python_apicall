"""Сквозные проверки адресата запроса и изоляции учётных данных."""

import logging

import httpx
import pytest

from api_call import ApiClient, RequestSpec
from api_call.processors import before


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames="path",
    argvalues=[
        "https://other.test/x",
        "//other.test/x",
        "/%2fother.test/x",
        "/%2500",
        r"/a\b",
        "/../outside",
        "/a/%2E%2e",
        "/%252e%252e%252foutside",
        "/a?b=c",
        "/a#x",
        "/{a.name}",
        "/{id:03d}",
        "/{bad",
    ],
)
async def test_bad_path(path: str) -> None:
    """
    Не передаёт авторизацию другому хосту даже при ошибке шаблона.
    """

    requests: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        """
        Записывает неожиданный сетевой вызов.
        """

        requests.append(request)
        return httpx.Response(status_code=200)

    async with ApiClient(
        base_url="https://first.test/api",
        auth=("user", "secret"),
        transport=httpx.MockTransport(handler=record),
    ) as client:
        with pytest.raises(expected_exception=ValueError):
            await client.get(path=path)()
    assert not requests


@pytest.mark.anyio
async def test_no_session_cookie_or_redirect() -> None:
    """
    Проверяет независимость операций после Set-Cookie и внешнего редиректа.
    """

    seen: list[httpx.Request] = []

    def redirect(request: httpx.Request) -> httpx.Response:
        """
        Имитирует сервис, выставляющий куки и отправляющий на другой хост.
        """

        seen.append(request)
        return httpx.Response(
            status_code=302,
            headers={
                "Set-Cookie": "from_server=abc; Path=/",
                "Location": "https://second.test/other",
            },
        )

    async with ApiClient(
        base_url="https://first.test/api",
        headers={"X-Key": "private"},
        transport=httpx.MockTransport(handler=redirect),
    ) as client:
        get = client.get(path="/orders")
        assert (await get()).status_code == 302
        await get()
        await get.headers(Cookie="explicit=value")

    assert len(seen) == 3
    for request in seen:
        assert request.url.host == "first.test"
    assert "cookie" not in seen[1].headers
    assert seen[2].headers["cookie"] == "explicit=value"


@pytest.mark.anyio
async def test_sensitive_data(caplog: pytest.LogCaptureFixture) -> None:
    """
    Исключает из диагностики библиотеки пароли, заголовки и тело запроса.
    """

    marker = "sensitive-marker"
    auth = before.bearer(lambda: marker)
    caplog.set_level(
        level=logging.DEBUG,
        logger="api_call",
    )
    async with ApiClient(
        base_url="https://example.test/api",
        headers={"X-Auth": marker},
        transport=httpx.MockTransport(
            handler=lambda _req: httpx.Response(status_code=200)
        ),
    ) as client:
        operation = client.post(path="/report").preprocessors(auth)
        call = operation(secret=marker).params(key=marker)
        for obj in (client, operation, call, auth):
            assert marker not in repr(obj)
        await call
    for event in caplog.records:
        if event.name.startswith("api_call"):
            assert marker not in event.getMessage()


@pytest.mark.anyio
async def test_check_after_preparation() -> None:
    """
    Повторно проверяет адрес, заголовки и конфликтующие тела после подготовки.
    """

    seen: list[httpx.Request] = []

    def capture(req: httpx.Request) -> httpx.Response:
        """
        Помечает попытку фактической отправки.
        """

        seen.append(req)
        return httpx.Response(status_code=200)

    def wrong_path(req: RequestSpec) -> RequestSpec:
        """
        Пытается обойти префикс доверенного сервиса.
        """

        req.path = "../secret"
        return req

    def two_bodies(req: RequestSpec) -> RequestSpec:
        """
        Добавляет несовместимое с JSON содержимое.
        """

        req.content = b"secret"
        return req

    def wrong_header(req: RequestSpec) -> RequestSpec:
        """
        Переопределяет хост через заголовок.
        """

        req.headers["Host"] = "other.test"
        return req

    async with ApiClient(
        base_url="https://first.test/api",
        transport=httpx.MockTransport(handler=capture),
    ) as client:
        op = client.post(path="/data")
        for step in (wrong_path, two_bodies, wrong_header):
            with pytest.raises(expected_exception=ValueError):
                await op(user=3).preprocessors(step)
        with pytest.raises(expected_exception=ValueError):
            await op().headers(Authorization="conflict").auth(("a", "b"))
        with pytest.raises(expected_exception=ValueError):
            await op().headers({"X-Test": "user\r\nHost: other.test"})
    assert not seen
