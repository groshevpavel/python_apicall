## apicall

`apicall` provides reusable asynchronous API calls on top of `httpx`.

```python
from apicall import ApiClient, RetryPolicy


client = ApiClient(
    client_name="reports-api",
    base_url="https://reports.example.com",
    headers={"Accept": "application/json"},
    retry_policy=RetryPolicy(max_attempts=3, backoff_factor=0.2),
)
get_report = client.api_call(path="/reports/{report_id}")


async def load_report(report_id: int) -> dict[str, object]:
    response = await get_report(path_params={"report_id": report_id})
    response.raise_for_status()
    return response.json()
```

`ApiClient` owns one lazily-created `httpx.AsyncClient` and supplies common
configuration to its `ApiCall` instances. Calls do not close their client;
close the client from the application lifecycle:

```python
await client.close()
```

It is also safe to use `ApiClient` as an async context manager. The retry
policy only retries configured idempotent methods and transport/status failures;
POST is not retried by default.

Middleware receives `(parameters, next_handler)` and is executed in declared
order: preprocessors before the request, then postprocessors after it.
