"""Уровень HTTP при вызове операций REST."""

import json

from email import policy
from email.parser import BytesParser
from io import BytesIO

import httpx
import pytest

from api_call import ApiClient, RequestSpec
from api_call.processors import before


pytestmark = pytest.mark.anyio


async def test_path_and_multiple_query_values() -> None:
    """
    Сохраняет регистр, нулевые значения и порядок в списках параметров.
    """

    with_host = httpx.MockTransport(
        handler=lambda _req: httpx.Response(status_code=200)
    )
    async with ApiClient(
        base_url="https://example.test/api",
        transport=with_host,
    ) as client:
        get = client.get(path="/items/{id}/related/{id}")
        response = await get(
            id="a/b?#%",
            tag=["x", "y"],
            empty="",
            active=False,
            count=0,
            before="left",
            after="right",
        )
        url = response.request.url
        assert url.raw_path.split(sep=b"?")[0] == (
            b"/api/items/a%2Fb%3F%23%25/related/a%2Fb%3F%23%25"
        )
        assert url.params.get_list(key="tag") == ["x", "y"]
        assert url.params["empty"] == ""
        assert url.params["active"] == "false"
        assert url.params["count"] == "0"
        assert url.params["before"] == "left"
        assert url.params["after"] == "right"
        root = client.get(path="/{id}")
        encoded = (await root(id="/a?#%")).request.url
        assert encoded.raw_path == b"/api/%2Fa%3F%23%25"
        assert encoded.host == "example.test"
        with pytest.raises(expected_exception=ValueError):
            await get()
        for bad in (".", "..", "", "../secret", "%2e%2e/x", "a\x00b"):
            with pytest.raises(expected_exception=ValueError):
                await get(id=bad)
        invalid: tuple[object, ...] = (None, [], {}, [1, None], float("nan"))
        for value in invalid:
            with pytest.raises(expected_exception=ValueError):
                await get(
                    id=3,
                    field=value,
                )


async def test_json_and_explicit_channels() -> None:
    """
    Отличает JSON null, отсутствие тела, пустой объект и массив.
    """

    async with ApiClient(
        base_url="https://orders.test/v1",
        transport=httpx.MockTransport(
            handler=lambda _req: httpx.Response(status_code=200)
        ),
    ) as client:
        post = client.post(path="/orders")
        assert (await post()).request.content == b"{}"
        assert (await post.body()).request.content == b"{}"
        assert (await post.content(b"")).request.content == b""
        assert (await post.params(page=1)).request.content == b""
        assert (await post.body(None)).request.content == b"null"
        assert (await post.body([0, False])).request.content == b"[0,false]"
        payload: dict[str, object] = {
            "name": "Заказ",
            "timeout": None,
            "values": [],
        }
        response = await post(**payload).params(dry=True)
        assert json.loads(s=response.request.content) == payload
        assert response.request.url.params["dry"] == "true"
        assert response.request.headers["content-type"] == "application/json"


async def test_form_and_multipart() -> None:
    """
    Сверяет содержимое полей без привязки к случайной границе multipart.
    """

    async with ApiClient(
        base_url="https://orders.test",
        transport=httpx.MockTransport(
            handler=lambda _req: httpx.Response(status_code=200)
        ),
    ) as client:
        upload = client.post(path="/upload")
        form = await upload.form(name="some text")
        assert form.request.content == b"name=some+text"
        stream = BytesIO(initial_bytes=b"payload")
        response = await upload.files(
            {"file": ("sample.txt", stream, "text/plain")}
        ).form(name="test")
        assert not stream.closed
        request = response.request
        mime = request.headers["Content-Type"]
        parsed = BytesParser(policy=policy.default).parsebytes(
            text=f"Content-Type: {mime}\r\n\r\n".encode() + request.content
        )
        parts = list(parsed.iter_parts())
        assert len(parts) == 2
        assert parts[0].get_payload(decode=True) == b"test"
        assert parts[1].get_filename() == "sample.txt"
        assert parts[1].get_payload(decode=True) == b"payload"


async def test_malformed_multipart() -> None:
    """
    Запрещает вставку заголовков в MIME-тип и потерю вложенных значений.
    """

    sent: list[httpx.Request] = []

    def capture(request: httpx.Request) -> httpx.Response:
        """
        Регистрирует попытку передать неверные поля формы.
        """

        sent.append(request)
        return httpx.Response(status_code=200)

    async with ApiClient(
        base_url="https://example.test",
        transport=httpx.MockTransport(handler=capture),
    ) as client:
        upload = client.post(path="/upload")
        with pytest.raises(expected_exception=ValueError):
            await upload.files(file=("a", b"data", "text/plain\r\nX: value"))
        with pytest.raises(expected_exception=ValueError):
            await upload.form(tag={"field": "value"})
    assert not sent


async def test_common_and_local_preprocessors() -> None:
    """
    Проверяет приоритет заголовков и вызов поставщика токена один раз.
    """

    calls = 0

    async def token() -> str:
        """
        Возвращает очередной токен из тестового источника.
        """

        nonlocal calls
        calls += 1
        return f"token-{calls}"

    def add_field(request: RequestSpec) -> RequestSpec:
        """
        Дополняет тело, сохраняя изоляцию от параметров вызывающего.
        """

        assert isinstance(request.json, dict)
        request.json["extra"] = True
        return request

    headers = {"X-Test": "default"}
    async with ApiClient(
        base_url="https://orders.test",
        preprocessors=(
            before.headers(headers),
            before.bearer(token),
            before.request_id,
        ),
        transport=httpx.MockTransport(
            handler=lambda _req: httpx.Response(status_code=200)
        ),
    ) as client:
        headers["X-Test"] = "changed"
        call = client.post(path="/order").preprocessors(add_field)
        payload = {"id": 42}
        first = (await call(**payload)).request
        second = (await call(**payload).headers({"x-test": "call"})).request

    assert payload == {"id": 42}
    assert json.loads(s=first.content) == {"id": 42, "extra": True}
    assert first.headers["X-Test"] == "default"
    assert second.headers["X-Test"] == "call"
    assert first.headers["X-Request-ID"] != second.headers["X-Request-ID"]
    assert first.headers["Authorization"] == "Bearer token-1"
    assert second.headers["Authorization"] == "Bearer token-2"
    assert calls == 2
