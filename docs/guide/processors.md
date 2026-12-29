# Prepare requests and transform results

A processor takes one value and returns the input for the next step. Add
steps to an operation for behavior you want on every call. Add them to a
pending call for a single request.

```python
from api_call.processors import after, before

find = client.get("/orders")
list_orders = find.preprocessors(before.request_id).postprocessors(
    after.json,
    after.pick("orders"),
)
orders = await list_orders(page=1)
count = await list_orders(page=2).postprocessors(len)
```

This example assumes an open [client](client.md) and a response shaped
like `{"orders": [{"id": "042"}]}`. The original `find` still returns an
HTTPX response. The second call returns the number of orders on page 2.

## Match the step to its input

| Processor | Effect |
| --- | --- |
| `before.headers(mapping)` | Fill missing headers and keep explicit values. |
| `before.request_id` | Set `X-Request-ID` if absent. All attempts share the ID. |
| `before.bearer(provider)` | Read a token and add an authorization header. |
| `after.raise_for_status` | Require HTTP 2xx and pass the response through. |
| `after.json` | Check an HTTP response and decode JSON, or decode JSON text or bytes. |
| `after.graphql.require_data` | Extract complete GraphQL data or raise `GraphQLError`. |
| `after.pick("orders")` | Select a mapping key, preserving an explicit null. |
| `after.as_model(T)` | Validate a result using Pydantic. |

Request processors run once before sending, in client, operation, then
call order. Response processors run once after the final response, in
operation then call order. Each group runs left to right. An exception stops
the chain. Processor errors never trigger another HTTP attempt.

## Use shorter names in chains

```python
localized = list_orders.before(before.headers({"Accept-Language": "en"}))
count = await localized(page=1).after(len)
```

`.before()` and `.after()` are aliases for `.preprocessors()` and
`.postprocessors()`. Use the full keyword names in configuration.
`ApiClient` takes `preprocessors=`. Operation factories take both
`preprocessors=` and `postprocessors=`. In `find(after=10)`, `after`
is a query field.

You can also import individual functions. The package exports the same
two modules under their longer names.

```python
from api_call import postprocessors, preprocessors
from api_call.processors import after, before
from api_call.processors.after import as_model
from api_call.processors.before import request_id

assert before is preprocessors and after is postprocessors
assert request_id is before.request_id and as_model is after.as_model
```

See [custom processors](custom-processors.md), [Pydantic](pydantic.md),
and the [processor reference](../reference/processors.md).

## Match processors to the protocol

A raw REST result is an `httpx.Response`. A successful GraphQL exchange
produces a `GraphQLResult`. Use `after.json` with an HTTP response and
`after.graphql.require_data` with a GraphQL result. Static type checkers
can miss a mismatched step in a dynamic pipeline.

A result processor runs after the upstream has received the request.
If a POST fails during validation, the order may already exist. Check the
upstream state before repeating a write.
