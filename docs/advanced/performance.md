# Performance

## Reuse a session

Create one client per service and authentication context on the event loop
that uses it. Defining an operation performs no network I/O. The first call
creates the HTTPX session. Further calls can reuse its connection pool.
Closing the client for every request prevents that reuse.

## Separate setup from request work

Create the operation and `after.as_model(Order)` once. The processor holds
a Pydantic type adapter, so the same adapter validates every response.
For a status-only check, use a raw REST response or `after.raise_for_status`
to skip JSON decoding.

## Bound concurrency and memory

Responses are buffered. With many large responses in flight, their combined
size and the parsed objects can dominate memory. Limit concurrent calls and
use pagination when the upstream supports it. A semaphore can limit active
requests. For very long input streams, also bound the number of tasks you
create. See [concurrent requests](../cookbook/concurrency.md).

## Measure the real workload

Track latency percentiles, attempt counts, payload sizes and failure rates
for a representative endpoint. Compare cold and reused connections separately.
A mock transport is useful for measuring processor work in isolation.
It does not measure DNS, TLS or upstream latency. Avoid including raw URLs,
tokens or response content in metrics.
