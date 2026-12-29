# Retry transient failures

The default is one attempt. Set a small retry budget on operations that
you can safely repeat. In this example the [client](client.md) can try
the first GET up to three times. The second GET runs once.

```python
from api_call import RetryPolicy

get_order = client.get(
    "/orders/{order_id}",
    retry=RetryPolicy(
        max_attempts=3,
        backoff_factor=0.2,
        jitter=0.1,
        max_backoff=2,
        max_elapsed=5,
    ),
)
response = await get_order(order_id=42)
once = await get_order(order_id=43).retry(None)
```

An operation's `retry=` replaces the client default. A pending call can
replace it once with `.retry(policy)` or disable it with `.retry(None)`.
The settings never stack.

## Check eligibility first

| Request | Retry behavior |
| --- | --- |
| GET, HEAD, OPTIONS | Eligible with a retry policy. |
| PUT, DELETE | Require explicit inclusion in `RetryPolicy.retry_methods` and a replayable body. |
| POST, PATCH, GraphQL, files, streams | Always sent at most once. |

For PUT or DELETE, confirm that replay is safe for the service before
including the method. Setting `retry_methods` replaces the entire set.
A lost response to a write can mean the server applied the change.

Eligible failures are HTTP 408, 429, 500, 502, 503, and 504, plus HTTPX
`ConnectError`, `ConnectTimeout`, `ReadTimeout`, and `ReadError`. Cancellation,
Tenacity's `TryAgain`, and processing failures never trigger another send.

## Bound the wait

The backoff doubles with each retry, with optional jitter. A valid
`Retry-After` gives the minimum wait. If it exceeds `max_backoff` or the
next attempt would miss `max_elapsed`, the client stops. It returns the last
response for normal processing or propagates the final exception.

A `tenacity.AsyncRetrying` template can narrow the conditions for GET,
HEAD, and OPTIONS. Supply an explicit `stop` strategy. Use `retry_if_result`
for statuses. The library caps this mode at 10 attempts. All retries must
start within 60 seconds of the first attempt.
See the [retry reference](../reference/retry.md) for
supported strategies and [timeouts](timeouts.md) for an overall deadline.

## Observe the attempts

The local transport below fails a GET once and also returns 503 for a POST.
Compare the send counts.

```python
--8<-- "examples/retries.py"
```
