# Return Pydantic models

Use `after.as_model` to validate a response before it reaches your
application. Pydantic v2 comes with the library. You choose which operations
perform validation.

## Return a model from REST

For an endpoint that returns `{"id": "042"}`, keep the ID as a string to
preserve leading zeros. The following snippets use an open [client](client.md).

```python
from pydantic import BaseModel

from api_call.processors import after


class Order(BaseModel):
    id: str


get_order = client.get("/orders/{order_id}").postprocessors(
    after.as_model(Order),
)
order = await get_order(order_id=42)
order_id = order.id
```

For an HTTPX response the processor first runs `after.json`. A non-2xx
status or invalid JSON raises `ApiError` before model validation. If the
decoded data fails the schema, Pydantic raises `ValidationError`.

## Validate a list inside a GraphQL response

```python
query = client.graphql(document="{ orders { id } }")
get_orders = query.postprocessors(
    after.graphql.require_data,
    after.pick("orders"),
    after.as_model(list[Order]),
)
orders = await get_orders()
```

The strict step rejects [partial results](graphql.md). The next step
selects the array, so Pydantic validates only the orders. A missing key
raises `KeyError`. An explicit null reaches the model validator.

## Control how values are decoded

`after.as_model(T)` creates one `TypeAdapter` when you declare the step.
You can also pass an existing adapter. The step calls `validate_python`
on decoded values, including strings selected by `after.pick`. For raw
JSON text or bytes, call `after.json` first.

```python
from pydantic import TypeAdapter

adapter = TypeAdapter[list[Order]](list[Order])
validate_orders = after.as_model(adapter)
orders = validate_orders(after.json('[{"id": "042"}]'))
```

The explicit generic argument keeps the inferred return type as
`list[Order]` with early Pydantic v2 releases as well. If you have no
existing adapter to reuse, `after.as_model(list[Order])` is sufficient.

Pydantic's strict mode follows Python input rules here. For example, a
strict date field can reject a decoded ISO date string even when a JSON
validator would accept it. See [Processors](processors.md) for the other
available transformations.
