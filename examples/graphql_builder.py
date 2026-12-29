"""Build a fresh GraphQL payload from typed keyword arguments."""

import asyncio
import json

import httpx

from api_call import ApiClient


class OrdersQuery:
    """
    Expose the GraphQL document and variables through a payload mapping.
    """

    def __init__(
        self,
        *,
        user_id: int,
    ) -> None:
        """
        Map the Python argument to the document's variable name.
        """

        self.payload: dict[str, object] = {
            "query": "query Orders($id: ID!) { orders(userId: $id) { id } }",
            "operationName": "Orders",
            "variables": {"id": user_id},
        }


def respond(request: httpx.Request) -> httpx.Response:
    """
    Check the generated request and return the user's orders.
    """

    assert request.method == "POST"
    payload = json.loads(s=request.content)
    assert payload["operationName"] == "Orders"
    user_id = payload["variables"]["id"]
    assert user_id in (42, 7)
    orders = [{"id": "042"}] if user_id == 42 else []
    return httpx.Response(
        status_code=200,
        json={"data": {"orders": orders}},
    )


async def main() -> None:
    """
    Call the same builder with the short and explicit argument forms.
    """

    async with ApiClient(
        base_url="https://orders.test",
        transport=httpx.MockTransport(handler=respond),
    ) as client:
        get_orders = client.graphql(build=OrdersQuery)
        first = await get_orders(user_id=42)
        second = await get_orders.arguments(user_id=7)
        assert first.require_data()["orders"] == [{"id": "042"}]
        assert second.require_data()["orders"] == []
        print("User 42 has one order and user 7 has none")


if __name__ == "__main__":
    asyncio.run(main=main())
