"""Exercise a real GraphQLuery builder against a synthetic orders API."""

import asyncio
import json

from dataclasses import dataclass
from importlib import import_module

import httpx
import pytest

from api_call import ApiClient


@dataclass
class Order:
    """
    Represent the order field selected by the query builder.
    """

    # GraphQLuery replaces the class attribute with a selectable field path.
    number: int = 0


@pytest.mark.anyio
async def test_graphqluery_pages_and_ready_payload() -> None:
    """
    Build independent pages and reuse the first page as a fixed request.
    """

    graphqluery = pytest.importorskip(modname="graphqluery")
    graphql = import_module(name="graphql")
    ir = import_module(name="graphqluery.schema_ir")
    schema = graphql.build_schema(
        source="""
        type Order { number: Int! }
        type Query { orders(page: Int!, page_size: Int!): [Order!]! }
        """
    )
    orders = ir.RootFieldIR(
        name="orders",
        operation="query",
        arguments=(
            ir.ArgumentIR(
                name="page",
                graphql_type="Int!",
                required=True,
            ),
            ir.ArgumentIR(
                name="page_size",
                graphql_type="Int!",
                required=True,
            ),
        ),
        return_type_name="Order",
        is_union=False,
        union_members=(),
        model_paths=(
            ir.TypePathIR(
                type_name="Order",
                path=(),
            ),
        ),
    )
    contract = ir.ContractIR(
        name="orders",
        schema=schema,
        root_fields={"orders": orders},
    )
    builder = graphqluery.query(
        model=Order,
        contract=contract,
        operation_name="ListOrders",
    ).select(Order.number)
    ready = builder.orders(
        page=1,
        page_size=10,
    )
    pages: list[int] = []

    def respond(request: httpx.Request) -> httpx.Response:
        """
        Check the compiled operation and echo the requested page number.
        """

        payload = json.loads(s=request.content)
        assert payload["operationName"] == "ListOrders"
        assert payload["query"] == ready.query
        assert payload["variables"]["page_size"] == 10
        page = payload["variables"]["page"]
        pages.append(page)
        return httpx.Response(
            status_code=200,
            json={"data": {"orders": [{"number": page}]}},
        )

    async with ApiClient(
        base_url="https://orders.test",
        transport=httpx.MockTransport(handler=respond),
    ) as client:
        query = client.graphql(build=builder.orders)
        fixed = client.graphql(build=lambda: ready)
        first, second = await asyncio.gather(
            query(
                page=1,
                page_size=10,
            ),
            query.arguments(
                page=2,
                page_size=10,
            ),
        )
        assert first.require_data() == {"orders": [{"number": 1}]}
        assert second.require_data() == {"orders": [{"number": 2}]}
        assert (await fixed()).require_data() == first.require_data()
        assert sorted(pages) == [1, 1, 2]
