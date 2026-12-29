# Client configuration

Import `ApiClient` from `api_call`. Configure defaults for one service and reuse its session.
Every factory returns an operation immediately. HTTP starts when you await a call.

::: api_call.ApiClient
    options:
      members: [is_closed, close]

## Operation factories

- [REST](rest.md) — `get`, `head`, `options`, `delete`, `post`, `put` and `patch`.
- [GraphQL](graphql.md) — `graphql` takes a document or a builder.

The [client guide](../guide/client.md) covers the service URL and headers.
See [client lifecycle](../guide/lifecycle.md) for shutdown and event loop rules.
