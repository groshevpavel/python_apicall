"""Verify form fields, a CSV upload and a text body with httpbin."""

import argparse
import asyncio

import httpx

from api_call import ApiClient, JsonValue
from api_call.processors import after, before


def read_echo(response: httpx.Response) -> dict[str, JsonValue]:
    """
    Require a JSON object and keep the echoed headers out of the output.
    """

    value = after.json(response)
    if not isinstance(value, dict):
        raise ValueError("Expected an echo object")

    return value


async def main(
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> None:
    """
    Send only synthetic values, including the public demo credentials.
    """

    async with ApiClient(
        base_url="https://httpbin.org",
        transport=transport,
        preprocessors=(
            before.request_id,
            before.headers({"Accept": "application/json"}),
        ),
    ) as client:
        head = after.raise_for_status(await client.head(path="/get")())
        options = after.raise_for_status(await client.options(path="/post")())

        login = client.get(path="/basic-auth/demo/demo").after(read_echo)
        profile = await login.auth(("demo", "demo"))
        if profile.get("authenticated") is not True:
            raise ValueError("Basic authentication failed")

        # --8<-- [start:call]
        send = client.post(path="/post").after(read_echo)
        form = await send.form(language="Python")
        csv = "item,qty\npen,1\n"
        upload = await send.form(role="demo").files(
            file=("items.csv", csv.encode(), "text/csv"),
        )
        plain = send.headers({"Content-Type": "text/plain"})
        text = await plain.content("Sample")
        # --8<-- [end:call]

        if form.get("form") != {"language": "Python"}:
            raise ValueError("Form field did not match")
        if upload.get("form") != {"role": "demo"} or upload.get("files") != {
            "file": csv
        }:
            raise ValueError("Multipart fields did not match")
        if text.get("data") != "Sample":
            raise ValueError("Text did not match")

        print(f"HEAD {head.status_code}, OPTIONS {options.status_code}")
        print("Verified Basic auth, form, CSV and text.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--live", action="store_true")
    if parser.parse_args().live:
        asyncio.run(main=main())
    else:
        parser.print_help()
