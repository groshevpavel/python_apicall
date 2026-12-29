# Limit concurrent requests

Reuse one operation and create a fresh call for each item. For a small
batch, `asyncio.gather` accepts pending calls directly and returns results
in input order.

```python
import asyncio

get_order = client.get("/orders/{id}")
first, second = await asyncio.gather(get_order(id="041"), get_order(id="042"))
```

## Bound the number of active calls

Wrap the await in `async with slots` using an `asyncio.Semaphore`. This
holds one slot through any retries and releases it on success, error, or
cancellation. Here a task group waits for four orders. The mock transport
records the peak number of requests in flight.

```python
--8<-- "examples/concurrency.py"
```

The peak should be two. A semaphore limits active work. For a very large
input, also use batches or a bounded queue to limit the number of waiting
tasks.

## Manage task lifetime

Use `asyncio.create_task(get_order(id="042").run())` when a scheduler
requires a coroutine. Create a fresh call for each task. Reusing the same
`PendingCall` in `gather` can cause asyncio to share a single result.

If one failure should cancel sibling tasks, use an `asyncio.TaskGroup` and
pass each call's `.run()` coroutine to `group.create_task`. Keep the
[client open](../guide/lifecycle.md) until the group exits. See also
[timeouts](../guide/timeouts.md).
