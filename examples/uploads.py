"""Send a file and a form field in one multipart request."""

import asyncio

from io import BytesIO

import httpx

from api_call import ApiClient


def respond(request: httpx.Request) -> httpx.Response:
    """
    Check the form and file parts after HTTPX encodes the request.
    """

    assert request.method == "POST"
    assert request.headers["Content-Type"].startswith("multipart/form-data;")
    assert b'name="region"\r\n\r\nwest' in request.content
    assert b'name="file"; filename="orders.csv"' in request.content
    assert b"id,quantity\n042,3" in request.content
    return httpx.Response(status_code=201)


async def main() -> None:
    """
    Keep the stream open until the upload finishes.
    """

    async with ApiClient(
        base_url="https://orders.test",
        transport=httpx.MockTransport(handler=respond),
    ) as client:
        upload = client.post(path="/imports")
        with BytesIO(initial_bytes=b"id,quantity\n042,3\n") as stream:
            response = await upload.form(region="west").files(
                file=("orders.csv", stream, "text/csv")
            )

        assert response.status_code == 201
        print("Uploaded orders.csv")


if __name__ == "__main__":
    asyncio.run(main=main())
