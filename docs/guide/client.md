# Configure a client

Create one `ApiClient` for operations that share a service, credentials, and
an asyncio event loop. Give it the common URL prefix and defaults. Set a
different timeout on a slow endpoint or add a header to just one call.
Run this example inside an async function using your service URL. The
[quick start](../getting-started/quickstart.md) runs entirely offline.

```python
from api_call import ApiClient

async with ApiClient(
    base_url="https://orders.test/api/v2",
    headers={"Accept-Language": "en"},
    timeout=5,
) as client:
    get_order = client.get("/orders/{order_id}")
    report = client.get("/report", timeout=30)

    order = await get_order(order_id=42).headers({"Accept-Language": "fr"})
    summary = await report()
```

Here the order request goes to `/api/v2/orders/42` with the French language
preference. The report still uses English. Both operations share one HTTPX
session, created on the first send.

## Choose a base URL

Use an absolute HTTP or HTTPS URL with an optional path prefix. Keep
credentials, query parameters, and fragments out of it. A leading slash
on an operation preserves the prefix. With the base URL above, `client.get()`
targets `/api/v2` and `client.get("/")` targets `/api/v2/`.

`client_name` defaults to the host plus any nonstandard port. You can give
the client a descriptive name. Two clients with the same name still own
separate connection pools.

## Decide where a setting belongs

| Setting | How the client combines values |
| --- | --- |
| Headers | Merge by case-insensitive name. Call values take priority over operation values, then client defaults. |
| Basic auth, timeout, retry policy | A more specific setting replaces the inherited value. |
| Request processors | Append steps in client, operation, then call order. |
| Response processors | Append steps on the operation, then the call. |

The default transport disables automatic redirects and environment proxies.
It does not carry server cookies into later calls. For credentials, see
[Authentication](authentication.md). For shutdown and reuse, see
[Client lifecycle](lifecycle.md) and the [client reference](../reference/client.md).
