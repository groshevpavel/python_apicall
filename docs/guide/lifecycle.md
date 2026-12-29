# Manage the client lifecycle

Keep the client open for as long as its operations are in use. In a script,
an async context manager handles cleanup even when a call fails.

```python
import httpx

from api_call import ApiClient


async def load_orders() -> tuple[httpx.Response, httpx.Response]:
    async with ApiClient(base_url="https://orders.test/api") as client:
        find = client.get("/orders")
        first = await find(page=1)
        second = await find(page=2)
        return first, second
```

Both requests use the same connection pool. A long-running service can
construct the client at startup and call `await client.close()` once during
shutdown. Keep each client on one asyncio event loop. If the application
uses multiple workers, create a client in each worker.

## Reuse the operation

Declaring an operation opens no connection. Calling the operation
captures a snapshot of ordinary input data in a new `PendingCall`. Request
processors, a GraphQL builder, and HTTP work begin when the call runs.
For example, schedule a call while your [client](client.md) is open.

```python
import asyncio

find = client.get("/orders")
pending = find(page=1)
task = asyncio.create_task(pending.run())
response = await task
```

`await pending` runs the same call directly. Use `.run()` when a scheduler
expects a coroutine. After the branch starts, another start or modification
raises `RuntimeError`, even if the first attempt failed or was cancelled.
Call `find(page=1)` again to make another request.

## Shut down cleanly

1. Stop scheduling work and await the tasks that should complete. The client
   only tracks a pending call once it starts.
2. Close the client. `is_closed` becomes true when shutdown starts. New
   registrations and calls are rejected. The client waits for active calls,
   including their processors, before closing its HTTPX session.
3. Keep the event loop running until shutdown completes. Cancelling one
   task waiting for `close()` leaves the shutdown task running.

Closing a client from its own active call raises `RuntimeError`. See
[bounded concurrency](../cookbook/concurrency.md), [FastAPI lifespan](../cookbook/fastapi.md),
and the [lifecycle internals](../advanced/lifecycle.md).
