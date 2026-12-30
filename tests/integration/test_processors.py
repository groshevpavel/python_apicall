import traceback

from typing import Never

import httpx
import pytest

from pydantic import BaseModel, TypeAdapter, ValidationError

from api_call import ApiClient, ApiError, RequestSpec, RetryPolicy
from api_call.processors import after


class Order(BaseModel):
    """
    Обязательное поле позволяет отличить отказ модели от ошибки JSON.
    """

    id: str


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames="status,body,expected",
    argvalues=[
        (200, b"false", False),
        (200, b"null", None),
        (200, b"{}", {}),
        (200, b"0", 0),
        (201, b"[]", []),
        (204, b"", None),
        (205, b"", None),
    ],
)
async def test_json_success(
    status: int,
    body: bytes,
    expected: object,
) -> None:
    """
    Проверяет пустые тела и сохранение типа ложных значений.
    """

    async with ApiClient(
        base_url="https://orders.test",
        transport=httpx.MockTransport(
            handler=lambda _request: httpx.Response(
                status_code=status,
                content=body,
            ),
        ),
    ) as client:
        value = await client.get(postprocessors=(after.json,))()
        assert type(value) is type(expected)
        assert value == expected
        assert await client.head().postprocessors(after.json)() is None


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames="status,body,kind",
    argvalues=[
        (200, b"", "decode"),
        (201, b"", "decode"),
        (200, b"marker", "decode"),
        (200, b'{"a":[NaN]}', "decode"),
        (200, b'{"a":[-Infinity]}', "decode"),
        (200, b'{"a":[Infinity]}', "decode"),
        (200, b'{"a":[1e9999]}', "decode"),
        (302, b"", "http"),
        (404, b"<marker>", "http"),
    ],
)
async def test_status_before_json_and_validation(
    status: int,
    body: bytes,
    kind: str,
) -> None:
    """
    Ошибка разбора сохраняет ответ и не воспроизводит запись.
    """

    responses: list[httpx.Response] = []

    def respond(_request: httpx.Request) -> httpx.Response:
        """
        Возвращает исходный ответ для проверки его идентичности.
        """

        response = httpx.Response(
            status_code=status,
            content=body,
        )
        responses.append(response)
        return response

    async with ApiClient(
        base_url="https://orders.test",
        transport=httpx.MockTransport(handler=respond),
    ) as client:
        operation = client.post().postprocessors(after.as_model(Order))
        with pytest.raises(expected_exception=ApiError) as error:
            await operation()
        assert responses == [error.value.response]
        assert error.value.kind == kind
        assert "marker" not in str(object=error.value)
        assert "marker" not in repr(error.value)
        assert "marker" not in "".join(traceback.format_exception(error.value))
        if status == 200:
            with pytest.raises(expected_exception=ApiError) as graphql:
                await client.graphql(document="{ orders }")()
            assert graphql.value.kind == "decode"


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames="invalid",
    argvalues=[
        float("nan"),
        float("inf"),
        float("-inf"),
        {1: "not a string"},
        b"data",
        (1, 2),
    ],
)
async def test_invalid_json_never_reaches_transport(invalid: object) -> None:
    """
    Отклоняет невалидный JSON на любой глубине в обоих протоколах.
    """

    async with ApiClient(
        base_url="https://orders.test",
        transport=httpx.MockTransport(handler=lambda _request: pytest.fail()),
    ) as client:
        with pytest.raises(expected_exception=ValueError):
            await client.post().body({"a": [invalid]})
        with pytest.raises(expected_exception=ValueError):
            await client.graphql(document="{ orders }")(a=[invalid])


def test_adapter_validates_python_once() -> None:
    """
    Уже декодированная строка остаётся строкой до явного разбора.
    """

    parse = after.as_model(Order)
    assert parse({"id": "042"}) == Order(id="042")
    adapter = TypeAdapter(type=list[Order])
    parse_many = after.as_model(adapter)
    assert parse_many([{"id": "ord_A1"}]) == [Order(id="ord_A1")]
    with pytest.raises(expected_exception=ValidationError):
        parse(httpx.Response(status_code=204))
    with pytest.raises(expected_exception=ValidationError):
        parse({})
    raw = after.pick("orders")({"orders": "[]"})
    assert isinstance(raw, str)
    with pytest.raises(expected_exception=ValidationError):
        parse_many(raw)
    assert parse_many(after.json(raw)) == []
    assert after.json(b"false") is False
    assert after.pick("orders")({"orders": None}) is None
    with pytest.raises(expected_exception=KeyError):
        after.pick("orders")({})
    with pytest.raises(expected_exception=TypeError):
        after.pick("orders")([])


@pytest.mark.anyio
async def test_processors_wrap_all_attempts_once() -> None:
    """
    Проверяет порядок, ожидание объекта и локальное дополнение цепочки.
    """

    events: list[str] = []
    statuses = iter([503, 200])

    def common(request: RequestSpec) -> RequestSpec:
        """
        Готовит общие поля.
        """

        events.append("client")
        return request

    class Prepare:
        """
        Подготавливает запрос асинхронно.
        """

        async def __call__(
            self,
            request: RequestSpec,
        ) -> RequestSpec:
            """
            Отмечает запуск процессора операции.
            """

            events.append("operation")
            return request

    def local(request: RequestSpec) -> RequestSpec:
        """
        Отмечает запуск локального процессора.
        """

        events.append("call")
        return request

    def respond(_request: httpx.Request) -> httpx.Response:
        """
        Возвращает временный отказ до успеха.
        """

        status = next(statuses)
        events.append(str(object=status))
        return httpx.Response(
            status_code=status,
            json={"id": "042"},
        )

    def check(response: httpx.Response) -> httpx.Response:
        """
        Проверяет ответ до разбора модели.
        """

        events.append("status")
        return after.raise_for_status(response)

    async def read(order: Order) -> str:
        """
        Извлекает результат модели.
        """

        events.append("model")
        return order.id

    async with ApiClient(
        base_url="https://orders.test",
        transport=httpx.MockTransport(handler=respond),
        preprocessors=(common,),
        retry=RetryPolicy(max_attempts=2),
    ) as client:
        query = client.get(
            preprocessors=(Prepare(),),
            postprocessors=(check,),
        ).postprocessors(after.json, after.as_model(Order))
        pending = query().preprocessors(local).postprocessors(read)
        assert not events
        assert await pending == "042"
        assert events == [
            "client",
            "operation",
            "call",
            "503",
            "200",
            "status",
            "model",
        ]


@pytest.mark.anyio
async def test_processor_errors_are_not_retried() -> None:
    """
    Ошибка подготовки отменяет отправку, ошибка постобработки сохраняется.
    """

    calls = 0
    failure = httpx.ReadTimeout(message="failure")

    def fail(_value: object) -> Never:
        """
        Имитирует технический сбой обработчика.
        """

        raise failure

    def respond(_request: httpx.Request) -> httpx.Response:
        """
        Считает попытки.
        """

        nonlocal calls
        calls += 1
        return httpx.Response(status_code=200)

    async with ApiClient(
        base_url="https://orders.test",
        transport=httpx.MockTransport(handler=respond),
        retry=RetryPolicy(max_attempts=3),
    ) as client:
        query = client.get()
        with pytest.raises(expected_exception=httpx.ReadTimeout) as preparation:
            await query().preprocessors(fail)
        assert preparation.value is failure
        assert calls == 0
        with pytest.raises(expected_exception=httpx.ReadTimeout) as processing:
            await query().postprocessors(fail)
        assert processing.value is failure
        assert calls == 1
