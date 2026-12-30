# Build a GraphQL request from Python arguments

Use `client.graphql(build=OrdersQuery)` when an application already has a
query builder or wants Python argument names that differ from GraphQL
variables. Use [a document](../guide/graphql.md) when the query text and
variable names are already a good fit.

## Define the builder contract

The builder must be a synchronous callable. It receives keyword arguments
once when the call runs and returns an object whose `.payload` is a mapping.

| Key | Expected value |
| --- | --- |
| `query` | Required nonempty document string |
| `operationName` | Optional nonempty operation name |
| `variables` | Optional mapping of variable names to JSON values |

Extra payload keys are rejected. The builder owns the document and operation
name, so leave `document=` and `operation_name=` out of the factory call.

## Map a Python name to a GraphQL variable

Here the Python argument `user_id` becomes the GraphQL variable `$id`.
The first call uses keyword arguments. The second uses `.arguments(...)`.
Both build a fresh payload.

```python
--8<-- "examples/graphql_builder.py"
```

To reuse an existing object, define `fixed = client.graphql(build=lambda: ready)`
and call `await fixed()`. Keep `ready.payload` stable while calls are pending.
Use `.variables(...)` only with a text document.

## Use GraphQLuery

An application on Python 3.12+ with GraphQLuery 0.3.0 installed separately
can pass a configured builder method directly. This example uses an
`orders` query that accepts a page number and page size.

```python
get_orders = client.graphql(build=builder.orders)
page = await get_orders(
    page=1,
    page_size=10,
)
data = page.require_data()
```

The same [result handling](../guide/graphql.md) works for either source.
See the [GraphQL reference](../reference/graphql.md) for factory options.
