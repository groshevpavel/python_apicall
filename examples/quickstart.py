"""Read the same order through REST and GraphQL on one client."""

import asyncio

import httpx

from pydantic import BaseModel

from api_call import ApiClient, RequestSpec, RetryPolicy
from api_call.processors import after, before


class Order(BaseModel):
    """
    Keep the leading zero in the service's order number.
    """

    id: str


def add_region(request: RequestSpec) -> RequestSpec:
    """
    Supply a default region for both operations.
    """

    request.headers.setdefault("X-Region", "west")
    return request


def respond(request: httpx.Request) -> httpx.Response:
    """
    Return the same record in two different response formats.
    """

    assert request.headers["X-Region"] == "west"
    order = {"id": "042"}
    if request.url.path == "/api/graphql":
        assert request.headers["X-Request-ID"]
        return httpx.Response(
            status_code=200,
            json={"data": {"orders": [order]}},
        )

    assert request.url.path == "/api/orders/42"
    return httpx.Response(
        status_code=200,
        json=order,
    )


async def main() -> None:
    """
    Define two operations and validate both responses as orders.
    """

    async with ApiClient(
        base_url="https://orders.test/api",
        transport=httpx.MockTransport(handler=respond),
        preprocessors=(add_region,),
        retry=RetryPolicy(
            max_attempts=3,
            backoff_factor=0.2,
        ),
    ) as client:
        # --8<-- [start:rest]
        get_order = client.get(path="/orders/{order_id}").after(
            after.as_model(Order),
        )

        order = await get_order(order_id=42)
        # --8<-- [end:rest]

        # --8<-- [start:graphql]
        query = client.graphql(
            document="""
                query Orders($userId: ID!) {
                    orders(userId: $userId) { id }
                }
            """,
            operation_name="Orders",
        ).before(before.request_id)
        get_orders = query.after(
            after.graphql.require_data,
            after.pick("orders"),
            after.as_model(list[Order]),
        )

        orders = await get_orders(userId=42)
        # --8<-- [end:graphql]

        assert orders == [order] and order.id == "042"
        print(f"REST and GraphQL returned order {order.id}")


if __name__ == "__main__":
    asyncio.run(main=main())
