# Handle errors and partial results

REST returns an `httpx.Response` by default, including for redirects and
errors. If a missing order is expected, check the status before parsing the
body. This example uses an open [client](client.md).

```python
from api_call.processors import after

find_order = client.get("/orders/{order_id}")
response = await find_order(order_id=42)
if response.status_code == 404:
    order = None
else:
    order = after.json(response)
```

You can still inspect `response.content` for the 404. If every non-2xx
status should fail, add `after.raise_for_status` to an operation that needs
the HTTPX response, or `after.json` to one that needs decoded data.

## Identify the failure

| `ApiError.kind` | When it occurs | What to inspect |
| --- | --- | --- |
| `http` | A status check fails or GraphQL receives a non-2xx response. | `.response.status_code` and the response body |
| `decode` | The input is invalid JSON or contains a nonfinite number. | `.response` when decoding an HTTP response |
| `protocol` | A successful GraphQL response has an invalid envelope. | `.response` |
| `graphql` | Strict extraction finds field errors or unavailable data. | `GraphQLError.result` and its `.errors` |

A successful HEAD response, status 204 or 205, and JSON `null` all yield
`None` through `after.json`. An empty 200 response to GET raises a decoding
error. The decoder rejects `NaN`, `Infinity`, and numeric overflow such as
`1e9999`.

## Keep the evidence you need

GraphQL can report errors alongside data even on HTTP 200. If partial
data is useful, inspect [the full result](graphql.md) before calling
`require_data()`. On a non-2xx response, `ApiError.result` is available
only for a valid GraphQL envelope with the media type
`application/graphql-response+json`. The HTTP response is still available
when the server returns ordinary `application/json`.

HTTPX can fail before it has a complete response. Network errors, broken
compression, or an invalid redirect location can surface as the original
HTTPX exception. Pydantic validation errors and exceptions from your own
processors also propagate. Catch the specific error your code can handle.
Keep credentials, URLs with query strings, and response bodies out of logs.

See the [exception reference](../reference/exceptions.md) and
[retry rules](retries.md).
