"""Inspect partial GraphQL data before deciding whether to reject it."""

import asyncio

import httpx

from api_call import ApiClient, GraphQLError


def respond(request: httpx.Request) -> httpx.Response:
    """
    Return an order even though its delivery estimate failed.
    """

    assert request.url.path == "/graphql"
    issue = {
        "message": "Estimate unavailable",
        "path": ["order", "estimate"],
    }
    return httpx.Response(
        status_code=200,
        json={
            "data": {"order": {"id": "042", "estimate": None}},
            "errors": [issue],
        },
    )


async def main() -> None:
    """
    Apply a strict check to the same response without a second request.
    """

    async with ApiClient(
        base_url="https://orders.test",
        transport=httpx.MockTransport(handler=respond),
    ) as client:
        query = client.graphql(document="{ order(id: 42) { id estimate } }")
        result = await query()

    assert result.data == {"order": {"id": "042", "estimate": None}}
    assert result.errors[0]["path"] == ["order", "estimate"]
    try:
        result.require_data()
    except GraphQLError as error:
        assert error.result is result
        print("Order 042 is available without a delivery estimate")
    else:
        raise AssertionError("Expected the strict check to reject partial data")


if __name__ == "__main__":
    asyncio.run(main=main())
