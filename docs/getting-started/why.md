# Why python-apicall?

Imagine a worker that reads one order for each incoming message. The URL,
status check and response schema stay the same. Only the order ID changes.

## Put the contract next to the endpoint

```python
from api_call.processors import after

get_order = client.get("/orders/{order_id}").after(after.as_model(Order))
order = await get_order(order_id=42)
```

Keep `get_order` for the next message. One call can set its own request ID
or disable retries without changing the others.

```python
order = await get_order(order_id=43).headers({"X-Request-ID": "job-8"}).retry(None)
```

## Choose the right level of control

| You need | Start with |
| --- | --- |
| Status, headers or a binary response | A [REST operation](../guide/rest.md) with no postprocessors |
| Validated application objects | [Pydantic models](../guide/pydantic.md) |
| The useful part of a GraphQL response with errors | [GraphQLResult](../reference/graphql.md) |
| A per-call change to parameters or the body | The [request builder](../guide/builder.md) |
| A single ad hoc request or streaming downloads | HTTPX directly |

The library provides an async HTTP boundary. Your application still chooses
its schemas, credentials, retry safety and business rules. Read the
[limitations](../advanced/limitations.md) before adopting it for a new service.
