"""Test the outgoing HTTP request without contacting a server."""

import asyncio

import httpx

from api_call import ApiClient
from api_call.processors import after


async def main() -> None:
    """
    Check the request path, repeated query keys and decoded response.
    """

    received: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        """
        Capture the request at the boundary where HTTPX would send it.
        """

        received.append(request)
        return httpx.Response(
            status_code=200,
            json={"orders": []},
        )

    async with ApiClient(
        base_url="https://orders.test/api",
        transport=httpx.MockTransport(handler=respond),
    ) as client:
        find = client.get(path="/users/{user_id}/orders").after(after.json)
        result = await find(
            user_id=42,
            status=["open", "paid"],
        )

    assert result == {"orders": []}
    assert len(received) == 1
    request = received[0]
    assert request.method == "GET"
    assert request.url.path == "/api/users/42/orders"
    assert request.url.params.get_list(key="status") == ["open", "paid"]
    print("Verified one GET request with two status values")


if __name__ == "__main__":
    asyncio.run(main=main())
