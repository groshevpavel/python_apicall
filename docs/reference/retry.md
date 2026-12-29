# Retry configuration

Set `retry=` on the client or operation. Override it for one call with
`.retry(policy)` or disable it with `.retry(None)`.

::: api_call.RetryPolicy
    options:
      members: []

## Policy fields

| Field | Default | Meaning |
| --- | --- | --- |
| `max_attempts` | `1` | Total sends, including the initial request |
| `backoff_factor` | `0.0` | Base delay in seconds for exponential backoff |
| `max_backoff` | `30.0` | Upper bound on the locally computed delay |
| `jitter` | `0.0` | Maximum random addition in seconds |
| `max_elapsed` | `None` | Time budget for starting retries |
| `retry_methods` | GET, HEAD, OPTIONS | Complete set of eligible methods |

Durations must be finite and nonnegative. `max_attempts` must be a positive
integer. The [retry guide](../guide/retries.md) lists eligible failure types,
the restrictions on PUT and DELETE, and how the client handles `Retry-After`.

## Tenacity

You can also supply `tenacity.AsyncRetrying` with an explicit stop strategy.
The client copies the template and enforces method and failure restrictions.
Custom sleep, lifecycle hooks and error callbacks are unsupported.
A [timeout](../guide/timeouts.md) controls HTTP phases independently.
