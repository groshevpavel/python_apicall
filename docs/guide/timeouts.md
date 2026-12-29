# Set timeouts and deadlines

Use an HTTP timeout to limit how long a request can wait in a particular
phase. Use `asyncio.timeout` around the call to bound the time your
application spends waiting for the whole operation.

## Set a per-phase timeout

On an open [client](client.md), give a download a short connection timeout
and more time to receive each chunk.

```python
import httpx

download = client.get(
    "/reports/{report_id}",
    timeout=httpx.Timeout(connect=2, read=20, write=5, pool=1),
)
response = await download(report_id=42)
```

| Phase | What can time out |
| --- | --- |
| `connect` | Establishing a connection |
| `read` | Waiting for the next chunk of response data |
| `write` | Sending a chunk of the request body |
| `pool` | Waiting for a connection from the pool |

A number sets all four phases in seconds. The client default is 60 seconds
per phase. Every value must be finite and positive, including all fields of
an `httpx.Timeout`. A call such as `download(report_id=42).timeout(3)`
replaces all four operation settings for that one download.

## Bound the whole call

```python
import asyncio

try:
    async with asyncio.timeout(10):
        response = await download(report_id=42)
except TimeoutError:
    response = None
```

The outer timeout covers asynchronous preparation, network waits, retry
delays, and asynchronous result processing. It uses task cancellation.
Synchronous work can delay cancellation until the next suspension point.

An HTTPX phase timeout raises `httpx.TimeoutException` or a subclass.
The outer asyncio deadline raises the built-in `TimeoutError` outside
the context manager. Handle them separately if the distinction matters.

[RetryPolicy](retries.md) checks `max_elapsed` before sleeping and again
before starting another attempt. A request already in flight can finish
after the retry budget expires. See [Errors](errors.md) for other failures.
