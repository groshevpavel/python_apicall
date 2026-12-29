# Test the request your application sends

Pass an `httpx.MockTransport` to `ApiClient`. Its handler receives the
request after URL rendering, header preparation, and body encoding. Return
a synthetic response to exercise the same result processors your application
uses with a live service.

## Verify the request and result together

This example checks the base URL prefix, path parameter, HTTP method,
and two values for the same query key. It also checks the number of
sends and the decoded result.

```python
--8<-- "examples/testing.py"
```

Use `request.url.params.get_list(key="status")` to inspect repeated values.
For JSON requests, decode `request.content` before comparing its fields.
For multipart bodies, verify the expected parts and let HTTPX choose the
boundary.

## Cover the failure paths

| Scenario | What to check |
| --- | --- |
| Invalid request data | The handler receives zero requests. |
| [GET returns 503, then 200](../guide/retries.md) | The send count matches the policy. Response processors see the final response once. |
| [Partial GraphQL response](../guide/graphql.md) | Usable fields survive, and strict extraction raises with the same result. |
| [Concurrent branches](concurrency.md) | One call's headers and settings do not leak into another. |

The mock bypasses sockets and TLS. Use a controlled local server when you
need to test connection reuse or real network timeouts.
