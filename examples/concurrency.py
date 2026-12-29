"""Share one operation and bound the number of requests in flight."""

import asyncio

import httpx

from api_call import ApiClient
from api_call.processors import after


async def main() -> None:
    """
    Fetch four orders with at most two requests active at once.
    """

    active = peak = 0

    async def respond(request: httpx.Request) -> httpx.Response:
        """
        Let other requests start before returning the requested ID.
        """

        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        try:
            await asyncio.sleep(delay=0)
            return httpx.Response(
                status_code=200,
                json={"id": request.url.path.rpartition("/")[-1]},
            )
        finally:
            active -= 1

    async with ApiClient(
        base_url="https://orders.test",
        transport=httpx.MockTransport(handler=respond),
    ) as client:
        get_order = client.get(path="/orders/{id}").after(
            after.json,
            after.pick("id"),
            after.as_model(str),
        )
        slots = asyncio.Semaphore(value=2)

        async def fetch(order_id: str) -> str:
            """
            Release the slot on success, error or cancellation.
            """

            async with slots:
                return await get_order(id=order_id)

        ids = ["041", "042", "043", "044"]
        tasks: list[asyncio.Task[str]] = []
        async with asyncio.TaskGroup() as group:
            for order_id in ids:
                task = group.create_task(coro=fetch(order_id=order_id))
                tasks.append(task)

        for expected, task in zip(ids, tasks, strict=True):
            assert task.result() == expected

        assert peak == 2
        print(f"Fetched {len(tasks)} orders with {peak} requests in flight")


if __name__ == "__main__":
    asyncio.run(main=main())
