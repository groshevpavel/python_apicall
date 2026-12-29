# Exceptions

Catch `GraphQLError` before `ApiError` when you want to recover partial
GraphQL data. Catch transport errors separately.

::: api_call.ApiError
    options:
      members: []

| `kind` | Failure |
| --- | --- |
| `http` | Non-2xx status checked by GraphQL or a REST processor |
| `decode` | JSON decoding failed |
| `protocol` | Invalid GraphQL response envelope |
| `graphql` | Data required but missing or accompanied by GraphQL errors |

::: api_call.GraphQLError
    options:
      members: []

## Other exceptions

- HTTPX transport exceptions propagate when attempts run out.
- Pydantic raises `ValidationError` when a value fails model validation.
- Invalid request configuration can raise `TypeError` or `ValueError`.
- Reusing a consumed branch or calling a closed client raises `RuntimeError`.
- Custom processor exceptions propagate to the caller.

See [error handling](../guide/errors.md) for examples and the
[security policy](../project/security.md) before recording response details.
