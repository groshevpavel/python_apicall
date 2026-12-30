"""Проверка внешнего потребителя wheel через mypy и локальный транспорт."""

import asyncio

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, assert_type

import httpx

from pydantic import BaseModel, TypeAdapter

from api_call import (
    ApiCall,
    ApiClient,
    GraphQLCall,
    GraphQLData,
    GraphQLResult,
    JsonValue,
    PendingCall,
    RetryPolicy,
    postprocessors,
    preprocessors,
)
from api_call.processors import after, before
from api_call.processors.after.graphql import require_data
from api_call.processors.before import request_id


class Order(BaseModel):
    """
    Строка сохраняет ведущие нули номера заказа.
    """

    id: str


@dataclass
class Ready:
    """
    Минимальный структурный контракт для конструктора GraphQL.
    """

    payload: Mapping[str, object]


def build(
    *,
    page: int,
) -> Ready:
    """
    Создаёт документ с типизированным аргументом.
    """

    return Ready(payload={"query": "{orders{id}}", "variables": {"page": page}})


async def read_order(response: httpx.Response) -> Order:
    """
    Асинхронно преобразует ответ в модель.
    """

    return postprocessors.as_model(Order)(response)


class ReadId:
    """
    Проверяет вывод типа для экземпляра асинхронного процессора.
    """

    async def __call__(
        self,
        order: Order,
        /,
    ) -> str:
        """
        Извлекает строковый номер.
        """

        return order.id


def respond(request: httpx.Request) -> httpx.Response:
    """
    Заменяет только внешний сервис.
    """

    order = {"id": "042"}
    if request.url.path == "/graphql":
        return httpx.Response(
            status_code=200,
            json={"data": {"orders": [order]}},
        )
    return httpx.Response(
        status_code=200,
        json=order,
    )


async def main() -> None:
    """
    Проверяет типы после одного await для всех способов регистрации.
    """

    async with ApiClient(
        base_url="https://orders.test",
        transport=httpx.MockTransport(handler=respond),
    ) as client:
        raw = client.get(path="/{id}")
        assert_type(raw, ApiCall[httpx.Response])
        assert_type(await raw(id=42), httpx.Response)
        assert_type(await raw.path(id=42).postprocessors(after.json), JsonValue)
        assert_type(await client.post().body(None), httpx.Response)
        short = raw.before(request_id).after(read_order, ReadId())
        assert_type(short, ApiCall[str])
        assert_type(await short(id=42), str)
        once = raw(id=42).before(preprocessors.request_id).after(read_order)
        _ = assert_type(once, PendingCall[Order])
        assert_type(await once.after(ReadId()), str)
        model = after.as_model(Order)
        order = client.get(postprocessors=(model,))
        _ = assert_type(order(), PendingCall[Order])
        if TYPE_CHECKING:
            request = order()
            # Если mypy пропустит потерю результата, сработает unused-ignore.
            request.retry(None)  # type: ignore[unused-awaitable]
            request = request.retry(None)
            assert_type(await request, Order)

        assert_type(await order().timeout(5), Order)
        assert_type(await order.retry(None).run(), Order)
        assert_type(await raw(id=1).postprocessors(after.json, model), Order)
        assert_type(await raw.postprocessors(after.json, model)(id=1), Order)
        parsed = client.get(
            postprocessors=(after.raise_for_status, after.json, model)
        )
        assert_type(await parsed(), Order)
        assert (await parsed()).id == "042"

        assert_type(await client.get(postprocessors=(read_order,))(), Order)
        assert_type(await order.postprocessors(ReadId())(), str)
        assert_type(await raw(id=1).postprocessors(read_order, ReadId()), str)
        assert_type(await raw.postprocessors(read_order, ReadId())(id=1), str)
        dynamic: tuple[Callable[..., object], ...] = (after.json, model)
        assert_type(await raw(id=42).postprocessors(*dynamic), object)
        assert_type(await client.get(postprocessors=dynamic)(), object)

        query = client.graphql(document="{orders{id}}")
        assert_type(query, GraphQLCall[GraphQLResult])
        assert_type(await query(variables={"x": 1}), GraphQLResult)
        strict = after.graphql.require_data
        pick = after.pick("orders")
        many = after.as_model(list[Order])
        adapter = after.as_model(TypeAdapter[list[Order]](type=list[Order]))
        assert_type(await query().postprocessors(strict), GraphQLData)
        assert_type(
            await query().postprocessors(strict, pick, many), list[Order]
        )
        orders = query.preprocessors(before.request_id).postprocessors(
            strict,
            pick,
            many,
        )
        assert_type(await orders(userId=42), list[Order])
        scoped = query.before(request_id).after(require_data, pick, many)
        assert_type(scoped, GraphQLCall[list[Order]])
        assert_type(await scoped().after(len), int)
        assert_type(await orders.variables(userId=42).retry(None), list[Order])
        pending = orders(userId=42).retry(RetryPolicy(max_attempts=3))
        assert_type(await pending.postprocessors(len), int)
        assert_type(await asyncio.create_task(coro=pending.run()), list[Order])
        items = client.graphql(
            document="{orders{id}}",
            postprocessors=(strict, pick, adapter),
        )
        assert_type(await items(), list[Order])
        assert await items() == [Order(id="042")]

        built = client.graphql(build=build)
        assert_type(await built(page=2), GraphQLResult)
        assert_type(await built.arguments(page=3), GraphQLResult)
        typed = built.postprocessors(strict, pick, many)
        assert_type(await typed(page=4), list[Order])
        pages = built.before(request_id).after(require_data, pick, many)
        page = pages(page=5)
        _ = assert_type(page, PendingCall[list[Order]])
        assert_type(await page.after(len), int)
        assert_type(await pages.arguments(page=6), list[Order])


if __name__ == "__main__":
    asyncio.run(main=main())
