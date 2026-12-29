# Share an API client in FastAPI

Create the client in the application's lifespan handler. Store a reusable
operation on `app.state` and call it from an async route. Each worker gets
its own connection pool, and the lifespan handler closes it at shutdown.

## Run a route without an upstream server

The example assumes FastAPI and an ASGI server such as Uvicorn are installed
in your application environment alongside `python-apicall`. Save it as
`app.py`. The outbound request uses `httpx.MockTransport`.

```python
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from pydantic import BaseModel

from api_call import ApiClient
from api_call.processors import after


class Order(BaseModel):
    id: str


def respond(request: httpx.Request) -> httpx.Response:
    order_id = request.url.path.rsplit("/", 1)[-1]
    return httpx.Response(200, json={"id": order_id})


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    async with ApiClient(
        base_url="https://orders.test/api",
        transport=httpx.MockTransport(respond),
    ) as client:
        app.state.get_order = client.get("/orders/{order_id}").postprocessors(
            after.as_model(Order),
        )
        yield


app = FastAPI(lifespan=lifespan)


@app.get("/orders/{order_id}")
async def read_order(order_id: int, request: Request) -> Order:
    return await request.app.state.get_order(order_id=order_id)
```

Run `python -m uvicorn app:app` from the same directory. A GET request to
`http://127.0.0.1:8000/orders/42` should return `{"id":"42"}`. When the
server shuts down, leaving `async with` waits for active calls to finish.

## Connect a real service

Change the base URL and remove the mock transport. Decide how to translate
[upstream errors](../guide/errors.md) into your application's responses.
Keep per-user credentials on individual calls. A token stored on the shared
operation would apply to every request handled by that worker.

See [client lifecycle](../guide/lifecycle.md) for shutdown details and
[testing](testing.md) for assertions on outbound requests.
