"""Compare simulated create, replace, edit and delete operations."""

import argparse
import asyncio

import httpx

from pydantic import BaseModel, Field

from api_call import ApiClient
from api_call.processors import after


class Post(BaseModel):
    """
    Use Python field names for the JSONPlaceholder response.
    """

    id: int
    user_id: int = Field(alias="userId")
    title: str
    body: str


async def main(
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> None:
    """
    Create a draft, then edit an existing post because writes do not persist.
    """

    client = ApiClient(
        base_url="https://jsonplaceholder.typicode.com",
        headers={"Accept": "application/json"},
        transport=transport,
    )
    try:
        posts = client.get(path="/posts").after(after.as_model(list[Post]))
        feed = await posts.params(userId=1)
        if not feed:
            raise ValueError("Expected posts from user 1")
        for post in feed:
            if post.user_id != 1:
                raise ValueError("The feed contains another user's post")

        create = client.post(path="/posts").after(after.as_model(Post))
        draft = await create(
            userId=1,
            title="Draft",
            body="First version",
        )
        print(f"User 1 has {len(feed)} posts. Created draft {draft.id}.")

        # --8<-- [start:call]
        path = "/posts/{post_id}"
        replace = client.put(path=path).after(after.as_model(Post))
        edit = client.patch(path=path).after(after.as_model(Post))
        replaced = await replace.path(post_id=1).body(
            id=1,
            userId=1,
            title="Published",
            body="Full replacement",
        )
        edited = await edit(
            post_id=1,
            title="Updated",
        )
        # --8<-- [end:call]
        if replaced.body != "Full replacement" or edited.title != "Updated":
            raise ValueError("Unexpected update response")
        print(f"PUT: {replaced.title}. PATCH: {edited.title}.")

        deleted = await client.delete(path=path)(post_id=1)
        after.raise_for_status(deleted)
        print(f"DELETE /posts/1 returned HTTP {deleted.status_code}.")
    finally:
        await client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--live", action="store_true")
    if parser.parse_args().live:
        asyncio.run(main=main())
    else:
        parser.print_help()
