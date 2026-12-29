# Architecture

The library separates long-lived configuration from one request's state.
An application can register an operation during startup and call it from
many tasks in the same event loop.

## Ownership

| Object | Owns | Lifetime |
| --- | --- | --- |
| [ApiClient](../reference/client.md) | Base URL, defaults and a lazy HTTPX session | One service and authentication context on one event loop |
| [ApiCall](../reference/rest.md) or [GraphQL operation](../reference/graphql.md) | Endpoint, routing, processors and overrides | Reusable until its client closes |
| [PendingCall](../reference/pending.md) | One branch of input values and settings | One execution |
| [RequestSpec](../reference/processors.md) | Prepared request data visible to preprocessors | One call, shared across eligible attempts |
| HTTPX response or [GraphQLResult](../reference/graphql.md) | Buffered response and protocol information | As long as the application retains it |

## Where to customize

Use a request processor for a token, signature or correlation ID. It runs
once per call. A response processor transforms the final result. A transport
adapts the HTTP exchange itself, as in the [testing recipe](../cookbook/testing.md).

Keep business rules in the application. For example, pagination needs to know
whether the upstream uses a cursor, a page number or a next link. The
[pagination recipe](../cookbook/pagination.md) shows where that decision belongs.

## Isolation

Headers and other call settings are kept separate across requests.
Processors supplied by the application may still share mutable state. Protect
shared token refreshes and keep request-specific identity out of global state.

The first branch to start reserves any open file or async byte stream it
inherited. Other branches sharing that resource cannot run. Branches can
reuse immutable bytes. Multipart requests bypass retries even when every
file part contains bytes.

See [concurrent requests](../cookbook/concurrency.md) and
[the request lifecycle](lifecycle.md).
