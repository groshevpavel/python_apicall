# Changelog

## 0.1.1rc1

This maintenance release keeps the public API and runtime dependencies of
`0.1.0`.

- Centralize validation and execution errors while preserving their messages.
- Add five runnable REST and GraphQL examples with offline tests for GitHub,
  Open-Meteo, JSONPlaceholder, httpbin and Countries.
- Show how to catch discarded `PendingCall` results with mypy's
  `unused-awaitable` check.
- Test the optional GraphQLuery builder with a self-contained orders schema.

## 0.1.0

This release brings reusable REST and GraphQL operations to Python 3.11 and
later. **Upgrading from 0.0.1 requires changes to imports and operation
definitions.** See the migration table below.

- Define reusable operations with HTTP method factories and GraphQL documents or builders.
- Pass short keyword arguments or build a single request one step at a time.
- Share an HTTPX session across operations and close it once at shutdown.
- Compose request and response processors, including Pydantic v2 type adapters.
- Configure retries with a bounded policy or a Tenacity template.
- Inspect GraphQL errors and partial data together, or require complete data.
- Run the examples locally with HTTPX mock transports.
- Receive English diagnostics for invalid GraphQL inputs, JSON values and field selection.

## Migrating from 0.0.1

| Previous API | Replacement |
| --- | --- |
| `import apicall` | `import api_call` |
| `client.api_call(...)` and `client.call(...)` | Method factories such as `client.get(...)` and `client.post(...)` |
| `AsyncApiCall`, `AsyncHttpClient` and `HttpClient` | `ApiClient` and its reusable operations |
| Middleware with `next_handler` | Single-argument request and response processors |
| `retry_policy=` | `retry=` |

Review your handling of non-2xx responses. REST returns an HTTPX response
by default. Use a status-checking processor when the caller expects an exception.

## 0.1.0rc1

The first release candidate introduced the new `api_call` API on TestPyPI.
Version `0.1.0` keeps the same API and dependencies.
