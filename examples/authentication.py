"""Read a fresh bearer token each time the same operation runs."""

import asyncio

import httpx

from api_call import ApiClient
from api_call.processors import before


async def main() -> None:
    """
    Simulate a token refresh without rebuilding the client.
    """

    token = "first"

    async def current_token() -> str:
        """
        In an application, await your token store here.
        """

        return token

    def respond(request: httpx.Request) -> httpx.Response:
        """
        Check that the request uses the current token.
        """

        assert request.headers["Authorization"] == f"Bearer {token}"
        return httpx.Response(status_code=200)

    async with ApiClient(
        base_url="https://orders.test",
        transport=httpx.MockTransport(handler=respond),
        preprocessors=(before.bearer(current_token),),
    ) as client:
        profile = client.get(path="/profile")
        first = await profile()
        token = "second"
        second = await profile()
        assert first.is_success and second.is_success
        print("Both requests used the current token")


if __name__ == "__main__":
    asyncio.run(main=main())
