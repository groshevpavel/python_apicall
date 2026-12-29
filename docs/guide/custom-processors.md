# Write a custom processor

Use a request processor for a rule shared by several endpoints. Use a
response processor to give callers a result that fits their task. A
regular function, an async function, or a callable object can do either job.

## Add a default and preserve overrides

This callable adds a region to every request made by a derived operation.
Using `setdefault` lets the caller override it.

```python
from dataclasses import dataclass

from api_call import RequestSpec


@dataclass(frozen=True)
class Region:
    name: str

    def __call__(self, request: RequestSpec) -> RequestSpec:
        request.headers.setdefault("X-Region", self.name)
        return request


regional = client.get("/orders").preprocessors(Region("west"))
response = await regional().headers({"X-Region": "east"})
```

The outgoing header is `east`. A later `await regional()` uses `west`.
Each call gets a fresh `RequestSpec`. Keep request-specific state there
because concurrent calls can share the same processor instance.

## Keep the processor contract small

- Accept a single positional argument. The library rejects signatures that
  cannot bind that argument and signatures using `*args`. It awaits a step's
  return value when it is awaitable.
- Return a `RequestSpec` from every request step. You can update headers
  and REST data. Changing the method, rendered path, or protocol fails
  validation. GraphQL also protects its body and protocol headers and
  rejects URL query parameters.
- Start a REST response chain with an `httpx.Response` and a GraphQL chain
  with a `GraphQLResult`. Each following step receives the previous result.
  For example, after `after.as_model(Order)` a step can accept an `Order`.
- Leave sending and retries to the client. A processor has no continuation
  to call. If preparation fails, the client sends nothing.

## Run the full example

The request processor sets the region. Once Pydantic has validated the
order, `count_items` adds the line quantities. The example returns 3 items
across two order lines and leaves the original operation available.

```python
--8<-- "examples/processors.py"
```

See [built-in processors](processors.md) and [error handling](errors.md).
