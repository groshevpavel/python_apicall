# Project Context

## Project Overview

`apicall` is a small asynchronous HTTP API-call library built on `httpx`.
It provides reusable endpoint definitions, middleware, shared client settings,
and bounded retries without coupling callers to FastAPI or another framework.

## Architecture

The public flow is:

`ApiClient` → `ApiCall` → middleware pipeline → `AsyncHttpClient` → `httpx.AsyncClient`

`ApiClient` owns shared configuration and the HTTP-session lifecycle. `ApiCall`
instances are lightweight endpoint definitions and never close their parent
client. `AsyncHttpClient` is the lower-level HTTPX adapter.

## Directory Structure

- `apicall/`: library implementation and public exports
- `tests/unit/`: deterministic utility tests
- `tests/integration/`: HTTPX `MockTransport` behavior tests
- `.github/workflows/ci.yml`: test, lint, and type-check workflow

## Dependencies

- Runtime: `httpx>=0.28.1`
- Quality tools are invoked with `uv run --with` in local commands and CI.
- Do not add framework, retry, or logging dependencies without approval.

## Conventions

- Python 3.11+
- Async I/O for HTTP operations
- `ruff` and `mypy --strict` are required for implementation changes
- Middleware receives `(parameters, next_handler)`
- Request parameters are treated as immutable by the request composer
- Do not log request bodies, credentials, or response content

## Known Patterns

- Configure service-wide settings once with `ApiClient`
- Define endpoint-specific calls with `client.api_call(...)`
- Pass `path_params` for URL formatting
- Use `RetryPolicy` explicitly; only configured idempotent methods retry
- Close clients in the host application's shutdown lifecycle or with
  `async with ApiClient(...)`

## Tech Debt Summary

See [TECHDEBT.md](TECHDEBT.md). Current open items are limited to dependency
group ergonomics and documenting replay constraints for streaming request
bodies during retries.
