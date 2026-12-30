---
description: Run five Python examples with GitHub REST, Open-Meteo, JSONPlaceholder, httpbin and Countries GraphQL, or exercise the same operations offline.
---

# Try a real API

Choose a task and copy the complete script from its page. Each file runs on
its own with Python 3.11+ and `python-apicall`. All five services accept
anonymous requests, subject to their public limits.

| API | What you'll do |
| --- | --- |
| [GitHub](github.md) | Read up to four release tags across two pages and handle a quota limit. |
| [Open-Meteo](open-meteo.md) | Compare temperature and wind in two cities concurrently. |
| [JSONPlaceholder](jsonplaceholder.md) | Replace a post with PUT and edit just its title with PATCH. |
| [httpbin](httpbin.md) | Verify the form, CSV and text received by an echo server. |
| [Countries](countries.md) | Look up capitals and languages with a GraphQL document and a builder. |

## Run your first example

Save the [Countries script](countries.md#complete-script) as `countries.py`.
In a virtual environment, install the library and run the file. Without
`--live` the script prints help and sends no requests.

```bash
python -m pip install python-apicall
python countries.py --live
```

```text
Japan: Tokyo (Japanese)
Germany: Berlin (German)
```

Working from the repository? Run `uv sync --locked` once, then use
`uv run python examples/real_apis/countries.py --live`. The same layout
applies to the [other four files](https://github.com/groshevpavel/python_apicall/tree/main/examples/real_apis).

The flag guards the command line. If you import an example and call `main()`
yourself, pass an [HTTPX mock transport](../cookbook/testing.md) to keep it
offline. For a first run without internet access, use the
[local quick start](../getting-started/quickstart.md).

## Find a feature

| Feature | Example | Further reading |
| --- | --- | --- |
| Reusable GET, path and query arguments, `.headers()` | [GitHub](github.md) | [Client defaults](../guide/client.md) and [cursor pagination](../cookbook/pagination.md) |
| POST, PUT, PATCH, DELETE, `.body()`, short calls | [JSONPlaceholder](jsonplaceholder.md) | [Request builder](../guide/builder.md) |
| HEAD, OPTIONS, form fields, files, raw text | [httpbin](httpbin.md) | [Uploads](../cookbook/uploads.md) |
| Basic auth per call and a Bearer provider | [httpbin](httpbin.md) and [GitHub](github.md) | [Token refresh](../cookbook/token-refresh.md) |
| `before.request_id`, `before.headers` and custom functions | [httpbin](httpbin.md) and [Open-Meteo](open-meteo.md) | [Write a callable class](../guide/custom-processors.md) |
| HTTP status checks, JSON decoding, field selection and Pydantic models | [Open-Meteo](open-meteo.md) and [GitHub](github.md) | [Reuse a `TypeAdapter`](../guide/pydantic.md#control-how-values-are-decoded) |
| GraphQL variables, builder arguments and strict data extraction | [Countries](countries.md) | [Partial results](../guide/graphql.md#try-a-partial-response-offline) and [builders](../cookbook/graphql-builders.md) |
| `RetryPolicy`, `.retry(None)` and Tenacity `AsyncRetrying` | [GitHub](github.md) and [Open-Meteo](open-meteo.md) | [Retry eligibility](../guide/retries.md) |
| `await`, `.run()`, parallel calls, timeout overrides | [Open-Meteo](open-meteo.md) | [Concurrency](../cookbook/concurrency.md) and [deadlines](../guide/timeouts.md) |
| Shared session, `async with` and explicit `close()` | [GitHub](github.md) and [JSONPlaceholder](jsonplaceholder.md) | [Client lifecycle](../guide/lifecycle.md) |

The examples use `.before()` and `.after()`. The longer names
`.preprocessors()` and `.postprocessors()` are aliases. The
[processor reference](../reference/processors.md) also lists the equivalent
imports.

## Reproduce failures offline

A public API may return different values every time, and some failures are
hard to trigger safely. The [example tests](https://github.com/groshevpavel/python_apicall/blob/main/tests/integration/test_real_apis.py)
run the same operations against controlled responses. From the repository root,
run those checks alongside the ten [offline examples](https://github.com/groshevpavel/python_apicall/tree/main/examples).

```bash
uv run python -m pytest -q tests/integration/test_examples.py tests/integration/test_real_apis.py
```

| Scenario | Reproducible check |
| --- | --- |
| A GET receives 429 or 503, exhausts its attempts or cannot honor `Retry-After` | [Retry limits](https://github.com/groshevpavel/python_apicall/blob/main/tests/integration/test_retries.py) |
| A write raises `httpx.ReadTimeout` after the request leaves the client | [Single-send behavior](https://github.com/groshevpavel/python_apicall/blob/main/tests/integration/test_retries.py) |
| A mutation fails, data arrives with errors or a builder returns an invalid payload | [GraphQL responses](https://github.com/groshevpavel/python_apicall/blob/main/tests/integration/test_graphql.py) |
| A processor receives invalid JSON or a value that violates its schema | [Processor errors](https://github.com/groshevpavel/python_apicall/blob/main/tests/integration/test_processors.py) |
| Two branches share a stream, or a call is awaited twice | [Pending calls](https://github.com/groshevpavel/python_apicall/blob/main/tests/integration/test_fluent.py) |
| An in-flight request is cancelled while the session closes | [Shutdown](https://github.com/groshevpavel/python_apicall/blob/main/tests/integration/test_lifecycle.py) |

See [error handling](../guide/errors.md) to distinguish `ApiError`,
`GraphQLError`, Pydantic validation failures and HTTPX transport errors.
