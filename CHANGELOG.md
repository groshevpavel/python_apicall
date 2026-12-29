# Changelog

## Unreleased · 0.1.0.dev0

The development version introduces a new public API for Python 3.11 and later.

- Define reusable operations with HTTP method factories and GraphQL documents or builders.
- Pass short keyword arguments or build a single request one step at a time.
- Share an HTTPX session across operations and close it once at shutdown.
- Compose request and response processors, including Pydantic v2 type adapters.
- Configure retries with a bounded policy or a Tenacity template.
- Inspect GraphQL errors and partial data together, or require complete data.
- Run the examples locally with HTTPX mock transports.
- Receive English diagnostics for invalid GraphQL inputs, JSON values and field selection.

## Migrating from 0.0.1

This version breaks compatibility with 0.0.1.

| Previous API | Replacement |
| --- | --- |
| `import apicall` | `import api_call` |
| `client.api_call(...)` and `client.call(...)` | Method factories such as `client.get(...)` and `client.post(...)` |
| `AsyncApiCall`, `AsyncHttpClient` and `HttpClient` | `ApiClient` and its reusable operations |
| Middleware with `next_handler` | Single-argument request and response processors |
| `retry_policy=` | `retry=` |

Review your handling of non-2xx responses. REST returns an HTTPX response
by default. Use a status-checking processor when the caller expects an exception.
