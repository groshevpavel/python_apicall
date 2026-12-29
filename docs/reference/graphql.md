# GraphQL

## Define an operation

::: api_call.ApiClient.graphql
    options:
      heading_level: 3

Use `document=` with an optional `operation_name=`, or `build=` with a
callable that owns its operation name. Both send a JSON POST to `/graphql`
under the base URL by default. See [builder payloads](../cookbook/graphql-builders.md).

::: api_call.GraphQLCall
    options:
      merge_init_into_class: false
      members: [__call__]

::: api_call.GraphQLResult
    options:
      members: [require_data]

## Response fields

| Field | Type and meaning |
| --- | --- |
| `response` | Original `httpx.Response` |
| `envelope` | Full JSON object, including additional server fields |
| `data` | `GraphQLData` or `None` |
| `errors` | List of validated error objects, empty on success |
| `extensions` | Server metadata or `None` |

`GraphQLData` is a dictionary with string keys and `JsonValue` values.
A `JsonValue` is a JSON scalar, null, a list of JSON values or a nested object.

`result.require_data()` and [after.graphql.require_data](processors.md)
perform the same check. If a response contains both data and errors, inspect
`result.data` and `result.errors` directly or catch [GraphQLError](exceptions.md).
