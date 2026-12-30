# How python-apicall works

See the [README](README.md) for usage examples. This guide covers how the
modules fit together, how a call runs, and how to check changes locally.
[api_call/__init__.py](api_call/__init__.py) defines the public API.

The application manages the client lifecycle, supplies tokens and models,
and defines what each service's fields mean. The core library is independent
of any web framework or service schema.

## From operation to result

1. [ApiClient](api_call/_httpx.py) validates the HTTP or HTTPS base URL,
   exposes a factory for each supported HTTP method, and combines client
   and operation settings. The default client name includes the hostname
   and any nonstandard port. Clients with the same name have separate sessions.
2. An [operation](api_call/_call.py) binds a REST path template, GraphQL
   document, or query builder to the transport. Each [PendingCall](api_call/_pending.py)
   captures its inputs when the branch is created. Both `await` and `run()`
   follow the same execution path. The call reserves its branch and any
   shared single-use resources before the first suspension point.
3. [Operation.execute](api_call/_operation.py) builds a fresh `RequestSpec`.
   [Processors](api_call/_processors.py) run from left to right. Client
   preprocessors run first, followed by those on the operation and the call.
   The library then checks that the method, path, and protocol are unchanged.
   For GraphQL, it also checks that the body is unchanged and that the URL
   has no query parameters.
4. [Request preparation](api_call/_request.py) and [validation](api_call/utils.py)
   cover the URL, headers, authentication, timeout, and allowed combinations
   of body formats. Header names are case-insensitive. Call headers override
   operation headers, which override client defaults. Basic authentication
   and an explicit `Authorization` header are mutually exclusive. Leave
   `Host`, `Content-Length`, and `Transfer-Encoding` to HTTPX.
5. [Transport](api_call/_transport.py) opens one HTTPX session per client
   on a single asyncio event loop and buffers responses in memory. A call
   stays active from request preparation through the last processor.
   `close()` stops accepting new calls and waits for active calls to finish.
   Shutdown continues even if the task awaiting `close()` is cancelled.
6. The [GraphQL parser](api_call/_graphql.py) uses the shared
   [strict JSON decoder](api_call/_response.py) and validates the response
   envelope. REST passes through the original HTTPX response. Operation
   postprocessors run first, followed by call postprocessors. Each step
   receives the previous step's result. Parsing and processing errors
   never trigger retries.

Built-in processors live in [before](api_call/processors/before/__init__.py)
and [after](api_call/processors/after/__init__.py). The `api_call` package
exports the same modules as `preprocessors` and `postprocessors`. On operations
and `PendingCall`, the `.before()` and `.after()` methods preserve the execution
order and return types of `.preprocessors()` and `.postprocessors()`.
The `client.post()` factory creates an HTTP POST operation.

The transport ignores proxy settings from the environment, disables automatic
redirects, and discards server cookies between calls. If the application
provides a custom transport, it must configure TLS, control where requests
go, and prevent nested retries. Configure HTTPX and application logging to
keep bodies, variables, URLs with query parameters, headers, and secrets
out of logs.

## Retries

[send_with_retry](api_call/_retry.py) controls all retries. A call's `retry`
setting replaces the operation's setting, which takes precedence over the
client default. An explicit `None` disables retries.

Retries require an eligible method. If the request has a body, the client
must be able to replay it. The client can retry HTTP status codes 408, 429,
500, 502, 503, and 504 and the HTTPX exceptions `ConnectError`,
`ConnectTimeout`, `ReadTimeout`, and `ReadError`.
Cancellation and Tenacity's `TryAgain` never trigger another attempt.

- In `RetryPolicy`, `max_attempts` defaults to 1 and includes the initial
  request. By default, `retry_methods` allows GET, HEAD, and OPTIONS. You can
  enable PUT and DELETE. Exponential backoff supports configurable jitter.
  The server's `Retry-After` sets the minimum delay. If it exceeds
  `max_backoff`, the client skips the retry. The client checks `max_elapsed`
  before sleeping and again before the next attempt. When retries end, it
  returns the last response or raises the last exception.
- A `tenacity.AsyncRetrying` template applies only to GET, HEAD, and OPTIONS.
  Set an explicit `stop` strategy such as `stop_after_attempt(3)`. The library
  caps each call at 10 attempts. All retries must start within 60 seconds
  of the first attempt. The template's `retry` predicate can narrow the set of
  eligible failures. Use `retry_if_result` for HTTP status codes. When `stop`
  runs, the proposed delay already accounts for `Retry-After`.
- Each call gets its own copy of the template and its own counters. The
  copies share the `retry`, `wait`, and `stop` strategy objects, so these must
  support concurrent calls. The client rejects `AsyncRetrying` subclasses
  and custom values for `sleep`, `before`, `after`, `before_sleep`,
  `retry_error_callback`, and `retry_error_cls`.
- The HTTPX timeout defaults to 60 seconds per phase. Once the retry
  budget expires, any request in progress can still finish. The application
  sets the overall deadline.

## Local checks

[CI](.github/workflows/ci.yml) tests Python 3.11 through 3.14. Run these commands
from the repository root, choosing the Python version in `uv sync`.

```bash
uv lock --check
uv sync --locked --python 3.12
uv run --no-sync ruff check --line-length 80 --extend-select ARG,E501 api_call tests examples scripts
uv run --no-sync ruff format --check --line-length 80 api_call tests examples scripts
uv run --no-sync mypy --strict api_call tests examples scripts
uv run --no-sync pytest -q
uv run --no-sync zensical build --clean --strict
uv run --no-sync python scripts/check_docs.py
uv build
```

CI also runs the full suite and the [consumer check](tests/typing_consumer.py)
outside the checkout against the installed wheel. It tests the newest
compatible runtime dependencies on each supported CI interpreter and the
declared minimum versions together on Python 3.11. The [GraphQL tests](tests/integration/test_graphql.py)
compare HTTP requests generated from `document` and `build` without an
external builder. [PayloadProvider](api_call/_graphql.py) defines the builder
interface. The application chooses the builder. The client validates its
`.payload` and sends the request.

The [integration test](tests/integration/test_graphqluery.py) uses a local
orders schema and an HTTPX mock transport. It exercises GraphQLuery's query
builder and skips when GraphQLuery is absent. To run it on Python 3.12+,
install a local GraphQLuery 0.3.0 wheel after `uv sync`, then run the test
without syncing again.

```bash
uv pip install --python .venv/bin/python /path/to/graphqluery-0.3.0-py3-none-any.whl
uv run --no-sync pytest -q tests/integration/test_graphqluery.py
```

## Documentation site

[Zensical](zensical.toml) builds Markdown, Python docstrings and the runnable
[examples](examples/) into the ignored `site/` directory. The default uv
environment installs both the `dev` and `docs` groups. Use
`uv sync --locked --no-group docs` for library-only development.
The [documentation workflow](.github/workflows/docs.yml) checks examples,
builds the site in strict mode and checks links on pull requests. A push
to `main` or a manual run on `main` also deploys the site to GitHub Pages
once the repository uses GitHub Actions as its Pages source.

Before a release, update the version in the package, the installation examples,
the version badge in [styles.css](docs/assets/styles.css) and the changelog.
The README uses absolute documentation and GitHub URLs so links survive
publication on PyPI. Verify these destinations before publishing the package
or articles. Follow the [release guide](RELEASING.md) to check a candidate
on TestPyPI and publish the stable tag.

Get approval before adding dependencies for frameworks, retries, or logging.
See [TECHDEBT.md](TECHDEBT.md) for known issues and their status.
