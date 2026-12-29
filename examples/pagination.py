"""Follow a cursor until the service returns the last page."""

import asyncio

import httpx

from pydantic import BaseModel

from api_call import ApiClient
from api_call.processors import after


class Page(BaseModel):
    """
    A missing or null cursor marks the end of the list.
    """

    ids: list[str]
    next_cursor: str | None = None


def respond(request: httpx.Request) -> httpx.Response:
    """
    Serve two pages and verify the cursor sent for the second page.
    """

    if "cursor" not in request.url.params:
        return httpx.Response(
            status_code=200,
            json={"ids": ["041", "042"], "next_cursor": "page-two"},
        )

    assert request.url.params["cursor"] == "page-two"
    return httpx.Response(
        status_code=200,
        json={"ids": ["043"]},
    )


async def main() -> None:
    """
    Stop if the server sends a cursor we have already used.
    """

    async with ApiClient(
        base_url="https://orders.test",
        transport=httpx.MockTransport(handler=respond),
    ) as client:
        get_page = client.get(path="/orders").after(after.as_model(Page))
        page = await get_page()
        ids = list(page.ids)
        seen: set[str] = set()
        while page.next_cursor is not None:
            cursor = page.next_cursor
            if cursor in seen:
                raise ValueError("Repeated pagination cursor")

            seen.add(cursor)
            page = await get_page(cursor=cursor)
            ids.extend(page.ids)

        assert ids == ["041", "042", "043"]
        print(f"Fetched orders {', '.join(ids)}")


if __name__ == "__main__":
    asyncio.run(main=main())
