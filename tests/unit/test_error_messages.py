"""Английские сообщения об ошибках в публичном API."""

import asyncio

from collections.abc import AsyncIterator
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest

from api_call import ApiClient, RequestSpec
from api_call.processors import after


PRIVATE = "private-marker"


@pytest.fixture
async def client() -> AsyncIterator[ApiClient]:
    """
    Прерывает тест, если некорректный запрос дошёл до транспорта.
    """

    async with ApiClient(
        base_url="https://orders.test",
        transport=httpx.MockTransport(handler=lambda _request: pytest.fail()),
    ) as api:
        yield api


@pytest.mark.anyio
async def test_invalid_graphql_payload(client: ApiClient) -> None:
    """
    Проверяет, что ошибка не раскрывает поля конструктора.
    """

    invalid = SimpleNamespace(payload={"query": "{ orders }", PRIVATE: 1})
    query = client.graphql(build=lambda: invalid)
    with pytest.raises(expected_exception=ValueError) as error:
        await query()
    assert error.value.args == ("Invalid GraphQL request body",)


@pytest.mark.anyio
async def test_builder_returning_a_coroutine(client: ApiClient) -> None:
    """
    Проверяет синхронную обёртку, вернувшую корутину при вызове.
    """

    build = Mock(side_effect=lambda: asyncio.sleep(delay=0))
    query = client.graphql(build=build)
    with pytest.raises(expected_exception=ValueError) as error:
        await query()
    build.assert_called_once_with()
    assert error.value.args == ("Expected a synchronous GraphQL builder",)


@pytest.mark.anyio
async def test_invalid_graphql_headers(
    client: ApiClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Проверяет замену заголовков HTTPX на обычный словарь.
    """

    def replace_headers(request: RequestSpec) -> RequestSpec:
        """
        Имитирует нетипизированный обработчик с неверным типом заголовков.
        """

        monkeypatch.setattr(
            target=request,
            name="headers",
            value={"X-Token": PRIVATE},
        )
        return request

    query = client.graphql(document="{ orders }").before(replace_headers)
    with pytest.raises(expected_exception=ValueError) as error:
        await query()
    assert error.value.args == ("Expected HTTPX headers for GraphQL",)


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames="name",
    argvalues=("Accept", "Content-Type"),
)
async def test_reserved_graphql_header(
    client: ApiClient,
    name: str,
) -> None:
    """
    В сообщении остаётся имя зарезервированного заголовка без его значения.
    """

    query = client.graphql(document="{ orders }")
    with pytest.raises(expected_exception=ValueError) as error:
        await query.headers({name: PRIVATE})
    assert error.value.args == (f"Invalid GraphQL header {name}",)


@pytest.mark.anyio
async def test_invalid_json_value(client: ApiClient) -> None:
    """
    Проверяет, что ошибка кодирования JSON не раскрывает данные запроса.
    """

    with pytest.raises(expected_exception=ValueError) as error:
        await client.post().body({PRIVATE: b"bytes"})
    assert error.value.args == ("Invalid JSON value",)


@pytest.mark.parametrize(
    argnames=("value", "kind", "message"),
    argvalues=(
        ([PRIVATE], TypeError, "Expected a mapping for field selection"),
        ({"other": PRIVATE}, KeyError, "Missing field"),
    ),
)
def test_pick_errors(
    value: object,
    kind: type[Exception],
    message: str,
) -> None:
    """
    Отличает неверный тип данных от отсутствующего ключа и скрывает оба.
    """

    with pytest.raises(expected_exception=kind) as error:
        after.pick(PRIVATE)(value)
    assert error.value.args == (message,)
