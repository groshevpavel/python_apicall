"""Compare how GET and POST handle the same temporary failure."""

import asyncio

from collections import Counter

import httpx

from api_call import ApiClient, RetryPolicy


async def main() -> None:
    """
    Allow two attempts and check which operation retries a 503.
    """

    attempts: Counter[str] = Counter()

    def respond(request: httpx.Request) -> httpx.Response:
        """
        Fail the first request for each HTTP method.
        """

        attempts[request.method] += 1
        if attempts[request.method] == 1:
            return httpx.Response(status_code=503)

        return httpx.Response(status_code=200)

    async with ApiClient(
        base_url="https://orders.test",
        transport=httpx.MockTransport(handler=respond),
        retry=RetryPolicy(max_attempts=2),
    ) as client:
        find = client.get(path="/orders")
        create = client.post(path="/orders")
        read = await find()
        write = await create(title="Notebook")

    assert read.status_code == 200
    assert write.status_code == 503
    assert attempts == {"GET": 2, "POST": 1}
    print("GET recovered on retry. POST returned 503 after one attempt.")


if __name__ == "__main__":
    asyncio.run(main=main())
