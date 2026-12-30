"""Короткие имена процессоров на операции и на одном вызове."""

import asyncio
import json

from types import SimpleNamespace

import httpx
import pytest

from api_call import ApiClient, postprocessors, preprocessors
from api_call.processors import after, before


pytestmark = pytest.mark.anyio


async def test_rest_aliases_keep_post_and_branches_independent() -> None:
    """
    Запускает ветви с разными заголовками и общей исходной операцией.
    """

    fields = {"before": 1, "after": 2}

    def reply(request: httpx.Request) -> httpx.Response:
        """
        Проверяет, что имена методов в данных попадают в тело POST.
        """

        assert request.method == "POST"
        assert json.loads(s=request.content) == fields
        return httpx.Response(
            status_code=200,
            json={"branch": request.headers.get(key="X-Branch")},
        )

    async with ApiClient(
        base_url="https://orders.test",
        transport=httpx.MockTransport(handler=reply),
    ) as client:
        save = client.post(path="/orders")
        prepare = before.headers({"X-Branch": "operation"})
        first = save.before(prepare).postprocessors(after.json)
        pending = save(**fields)
        second = pending.preprocessors(
            preprocessors.headers({"X-Branch": "call"})
        ).after(postprocessors.json, after.pick("branch"))
        pick = first.after(after.pick("branch"))
        operation, call = await asyncio.gather(pick(**fields), second)
        assert operation == "operation"
        assert call == "call"
        assert (await pending).json() == {"branch": None}
        assert (await save(**fields)).json() == {"branch": None}
        with pytest.raises(expected_exception=RuntimeError):
            _ = second.before(before.request_id)
        with pytest.raises(expected_exception=RuntimeError):
            _ = second.after(after.json)


async def test_graphql_aliases_preserve_document_and_builder() -> None:
    """
    Одинаковые шаги работают и с текстом, и с конструктором.
    """

    document = "query Orders { orders { id } }"

    def build(**fields: object) -> SimpleNamespace:
        """
        Получает в том числе поля before и after.
        """

        return SimpleNamespace(payload={"query": document, "variables": fields})

    def reply(request: httpx.Request) -> httpx.Response:
        """
        Проверяет оба уровня подготовки и исходные имена переменных.
        """

        assert request.headers["X-Request-ID"]
        assert request.headers["X-Source"] == "call"
        payload = json.loads(s=request.content)
        assert payload["variables"] == {"before": 1, "after": 2}
        return httpx.Response(
            status_code=200,
            json={"data": {"orders": [{"id": "42"}]}},
        )

    async with ApiClient(
        base_url="https://orders.test",
        transport=httpx.MockTransport(handler=reply),
    ) as client:
        query = client.graphql(document=document)
        built = client.graphql(build=build)
        for operation in (query, built):
            strict = operation.before(before.request_id).after(
                after.graphql.require_data
            )
            pending = strict(
                before=1,
                after=2,
            )
            tagged = pending.before(before.headers({"X-Source": "call"}))
            assert await tagged.after(after.pick("orders")) == [{"id": "42"}]
