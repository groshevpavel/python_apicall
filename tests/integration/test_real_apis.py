"""Проверки примеров публичных API без соединений с внешними сервисами."""

import asyncio
import json
import sys

from pathlib import Path
from runpy import run_path

import httpx
import pytest

from api_call import ApiError, GraphQLError


pytestmark = pytest.mark.anyio
SCRIPTS = Path(__file__).resolve().parents[2] / "examples" / "real_apis"


def script_path(name: str) -> str:
    """
    Возвращает полный путь к скрипту примера по имени без расширения.
    """

    return str(object=SCRIPTS / f"{name}.py")


@pytest.fixture(autouse=True)
def forbid_live_http(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Останавливает тест до выхода в сеть при потере тестового транспорта.
    """

    monkeypatch.setattr(
        target=httpx.AsyncHTTPTransport,
        name="handle_async_request",
        value=lambda *_: pytest.fail(reason="Запрос в обход MockTransport"),
    )


@pytest.mark.parametrize(
    argnames="name",
    argvalues=(
        "github",
        "open_meteo",
        "jsonplaceholder",
        "httpbin",
        "countries",
    ),
)
def test_script_requires_live_flag(
    name: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """
    Без явного согласия скрипт показывает инструкцию и не отправляет запрос.
    """

    path = script_path(name=name)
    monkeypatch.setattr(
        target=sys,
        name="argv",
        value=[path],
    )
    run_path(
        path_name=path,
        run_name="__main__",
    )
    output = capsys.readouterr()
    assert "--live" in output.out


@pytest.mark.parametrize(
    argnames="with_token",
    argvalues=(False, True),
)
def test_github_token_is_opt_in(
    with_token: bool,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """
    Наличие переменной окружения само по себе не разрешает отправку токена.
    """

    sent: list[str | None] = []

    async def record(
        _transport: httpx.AsyncHTTPTransport,
        request: httpx.Request,
    ) -> httpx.Response:
        """
        Перехватывает анонимный или авторизованный запрос без открытия сокета.
        """

        assert request.url.host == "api.github.com"
        sent.append(request.headers.get(key="Authorization"))
        return httpx.Response(
            status_code=200,
            json=[],
        )

    path = script_path(name="github")
    args = [path, "--live"]
    if with_token:
        args.append("--with-token")
    monkeypatch.setattr(
        target=sys,
        name="argv",
        value=args,
    )
    monkeypatch.setenv(
        name="APICALL_GITHUB_TOKEN",
        value="fixture-token",
    )
    monkeypatch.setattr(
        target=httpx.AsyncHTTPTransport,
        name="handle_async_request",
        value=record,
    )
    run_path(
        path_name=path,
        run_name="__main__",
    )
    assert sent == ["Bearer fixture-token" if with_token else None]
    output = capsys.readouterr()
    assert "fixture-token" not in output.out + output.err


async def test_github_releases(capsys: pytest.CaptureFixture[str]) -> None:
    """
    Отделяет повтор первой страницы от получения следующей с тем же токеном.
    """

    pages: list[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        """
        Возвращает сбой до первого успешного ответа и две полные страницы.
        """

        assert request.method == "GET"
        assert request.url.host == "api.github.com"
        assert request.url.path == "/repos/psf/requests/releases"
        assert request.headers["Authorization"] == "Bearer offline-token"
        assert request.headers["Accept"] == "application/vnd.github+json"
        assert request.headers["X-GitHub-Api-Version"] == "2026-03-10"
        assert request.url.params["per_page"] == "2"
        page = request.url.params["page"]
        pages.append(page)
        if len(pages) == 1:
            return httpx.Response(status_code=503)
        return httpx.Response(
            status_code=200,
            json=[{"tag_name": f"v{page}.1"}, {"tag_name": f"v{page}.0"}],
        )

    main = run_path(path_name=script_path(name="github"))["main"]
    await main(
        transport=httpx.MockTransport(handler=respond),
        token="offline-token",
    )
    assert pages == ["1", "1", "2"]
    output = capsys.readouterr()
    assert "v1.1" in output.out and "v2.0" in output.out
    assert "offline-token" not in output.out + output.err


@pytest.mark.parametrize(
    argnames=("status", "message"),
    argvalues=((403, "Rate limit"), (429, "Rate limit"), (404, "not found")),
)
async def test_github_stops_on_error(
    status: int,
    message: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """
    Вторая страница отключает повторы даже при ответе 429.
    """

    pages: list[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        """
        Подставляет анонимный ответ с исчерпанной квотой или недоступным URL.
        """

        assert "Authorization" not in request.headers
        pages.append(request.url.params["page"])
        if len(pages) == 1:
            return httpx.Response(
                status_code=200,
                json=[{"tag_name": "v2"}, {"tag_name": "v1"}],
            )
        return httpx.Response(
            status_code=status,
            headers={"X-RateLimit-Remaining": "0"},
            json={"message": "private details"},
        )

    main = run_path(path_name=script_path(name="github"))["main"]
    await main(transport=httpx.MockTransport(handler=respond))
    assert pages == ["1", "2"]
    output = capsys.readouterr()
    assert message in output.out
    assert "private details" not in output.out + output.err


async def test_parallel_weather(capsys: pytest.CaptureFixture[str]) -> None:
    """
    Оба города запрашиваются одновременно, повтор нужен только Берлину.
    """

    coordinates: list[str] = []
    together = asyncio.Event()

    async def respond(request: httpx.Request) -> httpx.Response:
        """
        Ждёт второй запрос и один раз возвращает временную ошибку.
        """

        assert request.method == "GET"
        assert request.url.host == "api.open-meteo.com"
        assert request.url.path == "/v1/forecast"
        params = request.url.params
        assert params["current"] == "temperature_2m,wind_speed_10m"
        location = f"{params['latitude']},{params['longitude']}"
        timeout = request.extensions["timeout"]
        assert timeout["read"] == (10 if location == "52.52,13.41" else 15)
        coordinates.append(location)
        if len(coordinates) == 2:
            together.set()
        await asyncio.wait_for(
            fut=together.wait(),
            timeout=2,
        )
        berlin = location == "52.52,13.41"
        if berlin and coordinates.count(location) == 1:
            return httpx.Response(status_code=503)
        return httpx.Response(
            status_code=200,
            json={
                "current": {
                    "temperature_2m": 10.5 if berlin else 21.5,
                    "wind_speed_10m": 4.5,
                }
            },
        )

    main = run_path(path_name=script_path(name="open_meteo"))["main"]
    await main(transport=httpx.MockTransport(handler=respond))
    assert sorted(coordinates) == [
        "35.68,139.69",
        "52.52,13.41",
        "52.52,13.41",
    ]
    output = capsys.readouterr().out
    assert "Berlin: 10.5" in output and "Tokyo: 21.5" in output
    assert "4.5" in output


async def test_jsonplaceholder_posts(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """
    Отличает полную замену от правки одного поля в независимых запросах.
    """

    methods: list[str] = []
    original = {"userId": 1, "id": 1, "title": "Original", "body": "Text"}

    def respond(request: httpx.Request) -> httpx.Response:
        """
        Имитирует запись без сохранения нового поста между запросами.
        """

        methods.append(request.method)
        assert request.url.host == "jsonplaceholder.typicode.com"
        if request.method == "GET":
            assert request.url.path == "/posts"
            assert request.url.params["userId"] == "1"
            return httpx.Response(
                status_code=200,
                json=[original],
            )
        if request.method == "POST":
            assert request.url.path == "/posts"
            draft = json.loads(s=request.content)
            assert draft == {
                "userId": 1,
                "title": "Draft",
                "body": "First version",
            }
            return httpx.Response(
                status_code=201,
                json={**draft, "id": 101},
            )

        assert request.url.path == "/posts/1"
        if request.method == "DELETE":
            assert not request.content
            return httpx.Response(
                status_code=200,
                json={},
            )
        fields = json.loads(s=request.content)
        if request.method == "PUT":
            assert fields == {
                "id": 1,
                "userId": 1,
                "title": "Published",
                "body": "Full replacement",
            }
        else:
            assert fields == {"title": "Updated"}
        return httpx.Response(
            status_code=200,
            json={**original, **fields},
        )

    main = run_path(path_name=script_path(name="jsonplaceholder"))["main"]
    await main(transport=httpx.MockTransport(handler=respond))
    assert methods == ["GET", "POST", "PUT", "PATCH", "DELETE"]
    assert "101" in capsys.readouterr().out


async def test_httpbin_encodings(capsys: pytest.CaptureFixture[str]) -> None:
    """
    Проверяет три формата тела и изоляцию учётных данных одного запроса.
    """

    ids: set[str] = set()
    routes: list[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        """
        Возвращает только ожидаемые поля и контрольную строку для вывода.
        """

        assert request.url.host == "httpbin.org"
        assert request.headers["Accept"] == "application/json"
        ids.add(request.headers["X-Request-ID"])
        routes.append(f"{request.method} {request.url.path}")
        if request.url.path == "/basic-auth/demo/demo":
            assert request.headers["Authorization"] == "Basic ZGVtbzpkZW1v"
            return httpx.Response(
                status_code=200,
                json={"authenticated": True},
            )
        assert "Authorization" not in request.headers
        if request.method != "POST":
            return httpx.Response(status_code=200)

        content_type = request.headers["Content-Type"]
        echo: dict[str, object] = {"origin": "private-address"}
        if content_type.startswith("multipart/form-data"):
            assert b'name="role"\r\n\r\ndemo' in request.content
            assert b'name="file"; filename="items.csv"' in request.content
            assert b"item,qty\npen,1\n" in request.content
            echo["form"] = {"role": "demo"}
            echo["files"] = {"file": "item,qty\npen,1\n"}
        elif content_type == "application/x-www-form-urlencoded":
            assert request.content == b"language=Python"
            echo["form"] = {"language": "Python"}
        else:
            assert content_type == "text/plain"
            assert request.content == b"Sample"
            echo["data"] = "Sample"
        return httpx.Response(
            status_code=200,
            json=echo,
        )

    main = run_path(path_name=script_path(name="httpbin"))["main"]
    await main(transport=httpx.MockTransport(handler=respond))
    assert routes == [
        "HEAD /get",
        "OPTIONS /post",
        "GET /basic-auth/demo/demo",
        "POST /post",
        "POST /post",
        "POST /post",
    ]
    assert len(ids) == len(routes)
    output = capsys.readouterr()
    assert "CSV" in output.out
    assert "private-address" not in output.out + output.err
    assert "ZGVtbzpkZW1v" not in output.out + output.err


async def test_countries_queries(capsys: pytest.CaptureFixture[str]) -> None:
    """
    Сверяет запросы конструктора и документа на границе HTTP.
    """

    codes: list[str] = []
    documents: set[str] = set()

    def respond(request: httpx.Request) -> httpx.Response:
        """
        Возвращает разные данные в зависимости от переданной переменной.
        """

        assert request.method == "POST"
        assert str(object=request.url) == "https://countries.trevorblades.com/"
        payload = json.loads(s=request.content)
        assert payload["operationName"] == "Country"
        assert "country(code: $code)" in payload["query"]
        documents.add(payload["query"])
        code = payload["variables"]["code"]
        codes.append(code)
        country = {
            "name": "Japan" if code == "JP" else "Germany",
            "capital": "Tokyo" if code == "JP" else "Berlin",
            "languages": [{"name": "Japanese" if code == "JP" else "German"}],
        }
        return httpx.Response(
            status_code=200,
            json={"data": {"country": country}},
        )

    main = run_path(path_name=script_path(name="countries"))["main"]
    await main(transport=httpx.MockTransport(handler=respond))
    assert codes == ["JP", "DE", "JP"]
    assert len(documents) == 1
    output = capsys.readouterr().out
    assert "Japan: Tokyo (Japanese)" in output
    assert "Germany: Berlin (German)" in output


async def test_countries_partial_data() -> None:
    """
    Ошибка поля доступна вместе с данными, повторного запроса нет.
    """

    requests: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        """
        Возвращает частичный ответ с ошибкой получения столицы.
        """

        requests.append(request)
        return httpx.Response(
            status_code=200,
            json={
                "data": {"country": {"name": "Japan", "capital": None}},
                "errors": [{"message": "Unavailable"}],
            },
        )

    main = run_path(path_name=script_path(name="countries"))["main"]
    with pytest.raises(expected_exception=GraphQLError) as exc:
        await main(transport=httpx.MockTransport(handler=respond))
    assert exc.value.result.errors == [{"message": "Unavailable"}]
    assert len(requests) == 1


@pytest.mark.parametrize(
    argnames="name",
    argvalues=("github", "jsonplaceholder", "httpbin"),
)
async def test_failed_http_response(name: str) -> None:
    """
    Примеры не выдают отказ в доступе за успешный ответ или лимит квоты.
    """

    main = run_path(path_name=script_path(name=name))["main"]
    transport = httpx.MockTransport(
        handler=lambda _: httpx.Response(status_code=403),
    )
    with pytest.raises(expected_exception=ApiError) as exc:
        await main(transport=transport)
    assert exc.value.kind == "http"
