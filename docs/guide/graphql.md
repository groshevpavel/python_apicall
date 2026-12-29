# Query a GraphQL API

Pass the document when you declare the operation and supply variables when
you call it. With an open [client](client.md), this sends a POST to
`/graphql` under the base URL prefix.

```python
query = client.graphql(
    document="query Orders($userId: ID!) { orders(userId: $userId) { id } }",
    operation_name="Orders",
)
result = await query(userId=42)
```

Use a static `path=` to change the endpoint, including `path=""` to target
the base URL itself. The client supplies `Content-Type` and `Accept`.
Conflicting values are rejected before the request goes out.

| Call | Value of the outgoing `variables` field |
| --- | --- |
| `query(userId=42)` or `query.variables({"userId": 42})` | `{"userId": 42}` |
| `query(variables={"userId": 42})` | `{"variables": {"userId": 42}}` |
| `query()` | Field omitted |
| `query.variables({})` | `{}` |

The client preserves JSON types and variable names. GraphQL accepts an
integer such as `42` for `ID!`. Model the returned ID as a string to preserve
values such as `"042"` or `"ord_A1"`.

## Choose how to handle field errors

A successful HTTP response can include both `data` and `errors`. Read both
on `GraphQLResult` if the application can display a partial result. The
result also exposes `.extensions`, the full JSON object in `.envelope`,
and the HTTP response in `.response`.

If you require a complete result, `result.require_data()` checks the
existing response locally. It returns the entire data object, including
an empty `{}`. Any reported error or missing data raises `GraphQLError`
with the original result in `.result`.

```python
from api_call.processors import after

get_orders = query.postprocessors(
    after.graphql.require_data,
    after.pick("orders"),
)
orders = await get_orders(userId=42)
```

This creates a strict operation while keeping `query` available for partial
results. Add [Pydantic validation](pydantic.md) after the field selection
if the caller needs typed objects.

## Try a partial response offline

The example handles usable data and checks the strict failure path on
the same response.

```python
--8<-- "examples/partial_results.py"
```

For non-2xx responses see [error handling](errors.md). For generated
documents see [GraphQL builders](../cookbook/graphql-builders.md) and the
[GraphQL reference](../reference/graphql.md).
