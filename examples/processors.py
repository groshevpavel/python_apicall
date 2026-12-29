"""Prepare a request and turn a validated response into an item count."""

import asyncio

import httpx

from pydantic import BaseModel

from api_call import ApiClient, RequestSpec
from api_call.processors import after


class Order(BaseModel):
    """
    Each line of the order has its own quantity.
    """

    quantities: list[int]


def add_region(request: RequestSpec) -> RequestSpec:
    """
    Keep the caller's region if one was supplied.
    """

    request.headers.setdefault("X-Region", "west")
    return request


def count_items(order: Order) -> int:
    """
    Sum quantities after Pydantic has validated the order.
    """

    return sum(order.quantities)


def respond(request: httpx.Request) -> httpx.Response:
    """
    Check the default header and return two order lines.
    """

    assert request.headers["X-Region"] == "west"
    return httpx.Response(
        status_code=200,
        json={"quantities": [1, 2]},
    )


async def main() -> None:
    """
    Keep the raw operation available alongside the processed one.
    """

    async with ApiClient(
        base_url="https://orders.test",
        transport=httpx.MockTransport(handler=respond),
    ) as client:
        get_order = client.get(path="/orders/{id}").before(add_region)
        get_count = get_order.after(after.as_model(Order), count_items)
        count = await get_count(id=42)
        assert count == 3
        print(f"Order 42 contains {count} items")


if __name__ == "__main__":
    asyncio.run(main=main())
