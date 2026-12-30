"""List up to four releases of Requests on GitHub."""

import argparse
import asyncio
import os

import httpx

from pydantic import BaseModel

from api_call import ApiClient, RetryPolicy
from api_call.processors import after, before


class Release(BaseModel):
    """
    Keep the version tag from each public release.
    """

    tag_name: str


async def main(
    *,
    transport: httpx.AsyncBaseTransport | None = None,
    token: str | None = None,
) -> None:
    """
    Retry the first page once and spend at most one call on the second.
    """

    async with ApiClient(
        base_url="https://api.github.com",
        headers={"Accept": "application/vnd.github+json"},
        retry=RetryPolicy(
            max_attempts=2,
            backoff_factor=1,
            max_elapsed=5,
        ),
        transport=transport,
    ) as client:
        releases = client.get(path="/repos/{owner}/{repo}/releases")
        if token is not None:
            releases = releases.before(before.bearer(lambda: token))

        parse_releases = after.as_model(list[Release])
        for page in (1, 2):
            # --8<-- [start:call]
            request = (
                releases.path(
                    owner="psf",
                    repo="requests",
                )
                .params(
                    per_page=2,
                    page=page,
                )
                .headers({"X-GitHub-Api-Version": "2026-03-10"})
            )
            if page == 2:
                request = request.retry(None)
            response = await request
            # --8<-- [end:call]
            remaining = response.headers.get(key="X-RateLimit-Remaining")
            if response.status_code == 429 or (
                response.status_code == 403 and remaining == "0"
            ):
                print("Rate limit reached. Wait for the quota to reset.")
                return
            if response.status_code == 404:
                print("Repository not found.")
                return

            items = parse_releases(response)
            if page == 1 and not items:
                print("No releases found.")
            for item in items:
                print(f"psf/requests: {item.tag_name}")
            if len(items) < 2:
                break


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--with-token", action="store_true")
    args = parser.parse_args()
    if args.live:
        key = os.getenv(key="APICALL_GITHUB_TOKEN") if args.with_token else None
        if args.with_token and not key:
            parser.error(
                message="Set APICALL_GITHUB_TOKEN or omit --with-token"
            )
        asyncio.run(main=main(token=key))
    else:
        parser.print_help()
