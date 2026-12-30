import asyncio
import json

from collections.abc import Callable, Mapping
from dataclasses import dataclass

import httpx
import pytest

from pydantic import BaseModel

from api_call import (
    ApiClient,
    ApiError,
    GraphQLError,
    GraphQLResult,
    RequestSpec,
    RetryPolicy,
)
from api_call.processors import after, before


pytestmark = pytest.mark.anyio
DOCUMENT = "query Orders($userId: ID!) { orders(userId: $userId) { id } }"
MEDIA = "application/graphql-response+json"
ACCEPT = f"{MEDIA}, application/json;q=0.9"
ENDPOINT = "https://orders.test/api"
ORDERS = [{"id": "042"}, {"id": "ord_A1"}]
ERRORS = [
    {
        "message": "marker",
        "path": ["orders", 0, "title"],
        "locations": [{"line": 2, "column": 3}],
        "extensions": {"code": 42},
        "extra": False,
    },
]


@dataclass
class Ready:
    """
    Передаёт готовое тело запроса без зависимости от конструктора.
    """

    payload: Mapping[str, object]


class Order(BaseModel):
    """
    Сохраняет идентификатор без числового преобразования.
    """

    id: str


async def test_documents_and_builders_send_the_same_post() -> None:
    """
    Проверяет три источника, обе формы вызова и смену переменных.
    """

    bodies: list[dict[str, object]] = []
    calls: list[dict[str, object]] = []

    def respond(request: httpx.Request) -> httpx.Response:
        """
        Записывает тело и проверяет единственные значения заголовков.
        """

        assert request.method == "POST"
        assert str(object=request.url) == f"{ENDPOINT}/graphql"
        assert request.headers.get_list(key="accept") == [ACCEPT]
        assert request.headers.get_list(key="content-type") == [
            "application/json"
        ]
        bodies.append(json.loads(s=request.content))
        return httpx.Response(
            status_code=200,
            json={"data": {}},
        )

    def build(**fields: object) -> Ready:
        """
        Передаёт все поля как данные приложения.
        """

        calls.append(fields)
        return Ready(payload={**base, "variables": fields})

    base = {"query": DOCUMENT, "operationName": "Orders"}
    fields = {
        "userId": 42,
        "variables": {"x": 1},
        "headers": 0,
        "retry": False,
        "operation_name": None,
        "before": "start",
        "after": "finish",
        "preprocessors": "",
        "postprocessors": [],
        "self": {"n": None},
    }
    expected = {**base, "variables": fields}
    ready = Ready(payload=expected)
    async with ApiClient(
        base_url=ENDPOINT,
        transport=httpx.MockTransport(handler=respond),
    ) as client:
        query = client.graphql(
            document=DOCUMENT,
            operation_name="Orders",
        )
        dynamic = client.graphql(build=build)
        fixed = client.graphql(build=lambda: ready)
        pending = dynamic(**fields)
        assert not calls and not bodies
        await pending
        await dynamic.arguments(fields)
        await fixed()
        await query(**fields)
        await query.variables(fields)
        await query.variables(**fields)
        assert calls == [fields, fields]
        assert bodies == [expected] * 6
        variables = bodies[0]["variables"]
        assert isinstance(variables, dict)
        assert variables["retry"] is False
        assert type(variables["userId"]) is int
        await query()
        await query.variables({})
        await query(userId="42")
        await client.graphql(document=DOCUMENT)()
        assert bodies[6:] == [
            base,
            {**base, "variables": {}},
            {**base, "variables": {"userId": "42"}},
            {"query": DOCUMENT},
        ]


async def test_parallel_variables_and_strict_model_branches() -> None:
    """
    Два вызова используют снимки, строгая ветвь сохраняет типы ID.
    """

    pages: list[int] = []

    async def respond(request: httpx.Request) -> httpx.Response:
        """
        Разделяет обработку запросов точкой переключения задач.
        """

        page = json.loads(s=request.content)["variables"]["filter"]["page"]
        await asyncio.sleep(delay=0)
        pages.append(page)
        return httpx.Response(
            status_code=200,
            json={"data": {"orders": ORDERS}},
        )

    async with ApiClient(
        base_url=ENDPOINT,
        transport=httpx.MockTransport(handler=respond),
    ) as client:
        query = client.graphql(document=DOCUMENT)
        strict = query.preprocessors(before.request_id).postprocessors(
            after.graphql.require_data,
            after.pick("orders"),
            after.as_model(list[Order]),
        )
        values = {"page": 1}
        first = strict(filter=values).postprocessors(len)
        values["page"] = 2
        second = strict.variables(filter=values).retry(None)
        count, models = await asyncio.gather(first, second.run())
        assert sorted(pages) == [1, 2]
        assert count == 2
        assert models == [Order(id="042"), Order(id="ord_A1")]
        raw = await query(filter=values)
        assert isinstance(raw, GraphQLResult)
        assert raw.require_data() == {"orders": ORDERS}


@pytest.mark.parametrize(
    argnames="data",
    argvalues=[
        {},
        {
            "rows": [None, 42, False, [], {}],
            "name": "example",
            "message": "ok",
            "__typename": "Order",
            "active": False,
            "count": 0,
            "empty": [],
            "title": None,
        },
    ],
)
async def test_data_is_interpreted_by_the_application(
    data: dict[str, object],
) -> None:
    """
    Пустой объект, скаляры в полях и имена схемы допустимы.
    """

    response = httpx.Response(
        status_code=200,
        json={"data": data},
    )
    async with ApiClient(
        base_url=ENDPOINT,
        transport=httpx.MockTransport(handler=lambda _request: response),
    ) as client:
        query = client.graphql(document=DOCUMENT)
        assert await query().postprocessors(after.graphql.require_data) == data


@pytest.mark.parametrize(
    argnames="partial",
    argvalues=[{}, {"data": None}, {"data": {"orders": ORDERS}}],
)
async def test_partial_results_stop_strict_processors(
    partial: dict[str, object],
) -> None:
    """
    Полный результат сохраняется в исключении, модель не вызывается.
    """

    envelope = {
        **partial,
        "errors": ERRORS,
        "extensions": {"debug": "marker"},
        "additional": 0,
    }
    responses: list[httpx.Response] = []

    def respond(request: httpx.Request) -> httpx.Response:
        """
        Выдаёт новый ответ для каждого вызова.
        """

        response = httpx.Response(
            status_code=200,
            json=envelope,
            request=request,
        )
        responses.append(response)
        return response

    def unexpected(_value: object) -> None:
        """
        Запрещает продолжение строгой цепочки.
        """

        pytest.fail(reason="Процессор получил неполные данные")

    async with ApiClient(
        base_url=ENDPOINT,
        transport=httpx.MockTransport(handler=respond),
    ) as client:
        query = client.graphql(document=DOCUMENT)
        result = await query()
        assert result.response is responses[0]
        assert result.envelope == envelope
        assert result.errors == ERRORS
        assert result.extensions == envelope["extensions"]
        assert result.data == partial.get("data")
        assert "marker" not in repr(result)
        with pytest.raises(expected_exception=GraphQLError) as local:
            result.require_data()
        assert local.value.result is result
        assert local.value.kind == "graphql"
        assert isinstance(local.value, ApiError)
        assert "marker" not in repr(local.value)
        assert "marker" not in str(object=local.value)
        assert len(responses) == 1
        strict = query.postprocessors(after.graphql.require_data)
        with pytest.raises(expected_exception=GraphQLError) as remote:
            await strict().postprocessors(unexpected)
        assert remote.value.result.envelope == envelope
        assert remote.value.response is responses[1]
        assert len(responses) == 2


@pytest.mark.parametrize(
    argnames="envelope",
    argvalues=[
        [],
        {},
        {"data": None},
        {"data": []},
        {"data": {}, "extensions": None},
        {"errors": []},
        {"errors": {}},
        {"errors": ["error"]},
        {"errors": [{}]},
        {"errors": [{"message": 0}]},
        {"errors": [{"message": "", "path": ["field", False]}]},
        {"errors": [{"message": "", "path": [-1]}]},
        {"errors": [{"message": "", "locations": [{"line": 1}]}]},
        {"errors": [{"message": "", "locations": [{"line": 1, "column": 0}]}]},
        {"errors": [{"message": "", "extensions": []}]},
    ],
)
async def test_malformed_envelopes(envelope: object) -> None:
    """
    Отличает ошибку конверта от ошибки JSON и ответа GraphQL.
    """

    response = httpx.Response(
        status_code=200,
        json=envelope,
    )
    async with ApiClient(
        base_url=ENDPOINT,
        transport=httpx.MockTransport(handler=lambda _request: response),
    ) as client:
        with pytest.raises(expected_exception=ApiError) as error:
            await client.graphql(document=DOCUMENT)()
        assert error.value.kind == "protocol"
        assert error.value.response is response


@pytest.mark.parametrize(
    argnames="status,media,body,attached",
    argvalues=[
        (400, f"{MEDIA.upper()}; charset=utf-8", None, True),
        (500, MEDIA, None, True),
        (400, "application/json", None, False),
        (400, "text/html", b"<error>", False),
        (400, MEDIA, b"broken", False),
        (400, MEDIA, b"{}", False),
        (400, MEDIA, b'{"data":{"x":NaN}}', False),
    ],
)
async def test_http_status_has_priority(
    status: int,
    media: str,
    body: bytes | None,
    attached: bool,
) -> None:
    """
    При отказе доверяет лишь валидному ответу специального типа.
    """

    calls = 0
    envelope = {"data": {"orders": []}, "errors": ERRORS}

    def respond(_request: httpx.Request) -> httpx.Response:
        """
        Считает попытки отправки мутации.
        """

        nonlocal calls
        calls += 1
        return httpx.Response(
            status_code=status,
            headers={"Content-Type": media},
            content=body or json.dumps(obj=envelope).encode(),
        )

    async with ApiClient(
        base_url=ENDPOINT,
        transport=httpx.MockTransport(handler=respond),
    ) as client:
        mutation = client.graphql(
            document="mutation { create }",
            postprocessors=(after.graphql.require_data,),
        )
        with pytest.raises(expected_exception=ApiError) as error:
            await mutation.retry(RetryPolicy(max_attempts=3))
        assert calls == 1
        assert error.value.kind == "http"
        assert error.value.response is not None
        assert error.value.response.status_code == status
        if attached:
            assert error.value.result is not None
            assert error.value.result.response is error.value.response
            assert error.value.result.envelope == envelope
        else:
            assert error.value.result is None


@pytest.mark.parametrize(
    argnames="payload",
    argvalues=[
        {},
        {"query": " "},
        {"query": 1},
        {"query": DOCUMENT, "operationName": []},
        {"query": DOCUMENT, "operationName": " "},
        {"query": DOCUMENT, "unknown": 1},
        {"query": DOCUMENT, "variables": []},
        {"query": DOCUMENT, "variables": {"page": float("inf")}},
    ],
)
async def test_invalid_payloads_and_source_conflicts(
    payload: dict[str, object],
) -> None:
    """
    Некорректный конструктор или источник не приводит к запросу.
    """

    async with ApiClient(
        base_url=ENDPOINT,
        transport=httpx.MockTransport(handler=lambda _request: pytest.fail()),
    ) as client:

        def build() -> Ready:
            """
            Подставляет невалидное тело.
            """

            return Ready(payload=payload)

        with pytest.raises(expected_exception=ValueError):
            await client.graphql(build=build)()
        # Эти комбинации намеренно отсутствуют в перегрузках фабрики.
        register: Callable[..., object] = client.graphql
        with pytest.raises(expected_exception=ValueError):
            register(
                document=DOCUMENT,
                build=build,
            )
        with pytest.raises(expected_exception=ValueError):
            register(
                operation_name="Orders",
                build=build,
            )
        with pytest.raises(expected_exception=ValueError):
            client.graphql(document="  ")


@pytest.mark.parametrize(
    argnames="name",
    argvalues=["Accept", "Content-Type"],
)
async def test_reserved_headers(name: str) -> None:
    """
    Отклоняет конфликт на каждом уровне, замену, удаление и дубликат.
    """

    invalid = {name.lower(): "text/plain"}

    def change(request: RequestSpec) -> RequestSpec:
        """
        Меняет значение заголовка.
        """

        request.headers.update(headers=invalid)
        return request

    def remove(request: RequestSpec) -> RequestSpec:
        """
        Удаляет обязательный заголовок.
        """

        del request.headers[name]
        return request

    def duplicate(request: RequestSpec) -> RequestSpec:
        """
        Вставляет ещё один заголовок с тем же значением.
        """

        pairs = request.headers.multi_items()
        pairs.append((name, request.headers[name]))
        request.headers.update(headers=httpx.Headers(headers=pairs))
        return request

    transport = httpx.MockTransport(handler=lambda _request: pytest.fail())
    async with ApiClient(
        base_url=ENDPOINT,
        transport=transport,
        headers=invalid,
    ) as client:
        with pytest.raises(expected_exception=ValueError):
            await client.graphql(document=DOCUMENT)()

    async with ApiClient(
        base_url=ENDPOINT,
        transport=transport,
    ) as client:
        with pytest.raises(expected_exception=ValueError):
            await client.graphql(
                document=DOCUMENT,
                headers=invalid,
            )()
        query = client.graphql(document=DOCUMENT)
        with pytest.raises(expected_exception=ValueError):
            await query.headers(invalid)
        for step in (change, remove, duplicate, before.headers(invalid)):
            with pytest.raises(expected_exception=ValueError):
                await query.preprocessors(step)()


async def test_builder_payload_is_isolated_from_processors() -> None:
    """
    Запрещает замену числа на логическое значение и защищает готовое тело.
    """

    ready = Ready(payload={"query": DOCUMENT, "variables": {"userId": 1}})

    def tamper(request: RequestSpec) -> RequestSpec:
        """
        Подмена значения оставляет словари равными при обычном сравнении.
        """

        assert isinstance(request.json, dict)
        request.json["variables"]["userId"] = True
        return request

    async with ApiClient(
        base_url=ENDPOINT,
        transport=httpx.MockTransport(handler=lambda _request: pytest.fail()),
    ) as client:
        query = client.graphql(build=lambda: ready)
        with pytest.raises(expected_exception=ValueError):
            await query.preprocessors(tamper)()
        original = ready.payload["variables"]
        assert isinstance(original, dict)
        assert type(original["userId"]) is int


@pytest.mark.parametrize(
    argnames="prefix,path,expected",
    argvalues=[
        ("", "", "/"),
        ("", "/", "/"),
        ("/api", "", "/api"),
        ("/api", "/", "/api/"),
        ("/api/", "", "/api/"),
        ("/api/", "/", "/api/"),
        ("/api/", "/v2", "/api/v2"),
    ],
)
async def test_explicit_graphql_path_with_reserved_headers(
    prefix: str,
    path: str,
    expected: str,
) -> None:
    """
    Отличает явный путь от стандартного и допускает заголовки протокола.
    """

    def padded(request: RequestSpec) -> RequestSpec:
        """
        Оставляет разрешённые внешние пробелы.
        """

        request.headers["Accept"] = f" {ACCEPT} "
        return request

    def respond(request: httpx.Request) -> httpx.Response:
        """
        На транспорт уходит канонический заголовок без внешних пробелов.
        """

        assert request.url.path == expected
        assert request.headers.get_list(key="accept") == [ACCEPT]
        return httpx.Response(
            status_code=200,
            json={"data": {}},
        )

    async with ApiClient(
        base_url=f"https://orders.test{prefix}",
        transport=httpx.MockTransport(handler=respond),
        headers={"accept": ACCEPT},
    ) as client:
        query = client.graphql(
            document=DOCUMENT,
            path=path,
            headers={"ACCEPT": f" {ACCEPT}"},
            preprocessors=(padded,),
        )
        result = await query.headers({"Accept": ACCEPT})
        assert result.errors == []
        assert result.extensions is None


async def test_channels_are_mutually_exclusive() -> None:
    """
    Конфликты отсекаются до вызова конструктора или транспорта.
    """

    def forbidden() -> Ready:
        """
        Конструктор не участвует в валидации каналов вызова.
        """

        pytest.fail()

    async with ApiClient(
        base_url=ENDPOINT,
        transport=httpx.MockTransport(handler=lambda _request: pytest.fail()),
    ) as client:
        document = client.graphql(document=DOCUMENT)
        build = client.graphql(build=forbidden)
        with pytest.raises(expected_exception=ValueError):
            await document().variables(page=2)
        with pytest.raises(expected_exception=ValueError):
            await document.variables(page=1).variables(page=2)
        with pytest.raises(expected_exception=ValueError):
            await document.variables(page=1).arguments(page=2)
        with pytest.raises(expected_exception=ValueError):
            await document().body({})
        with pytest.raises(expected_exception=ValueError):
            await build().arguments(page=1)
        with pytest.raises(expected_exception=ValueError):
            await build.arguments(page=1).arguments(page=2)
        with pytest.raises(expected_exception=ValueError):
            await build.arguments(page=1).variables(page=2)
