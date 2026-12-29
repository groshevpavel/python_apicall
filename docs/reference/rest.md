# REST operations

## HTTP method factories

Each `ApiClient` instance provides seven factories. All accept the same
parameters. Only the method and short-form field routing differ.

| Factory | Keyword arguments left after path substitution |
| --- | --- |
| `client.get(path, **options)` | URL query |
| `client.head(path, **options)` | URL query |
| `client.options(path, **options)` | URL query |
| `client.delete(path, **options)` | URL query |
| `client.post(path, **options)` | JSON object |
| `client.put(path, **options)` | JSON object |
| `client.patch(path, **options)` | JSON object |

`path` defaults to an empty string. A leading slash preserves the path
prefix of the base URL. Use `{name}` for a path parameter.

| Keyword option | Value |
| --- | --- |
| `headers` | Header mapping or `httpx.Headers`, merged over the client defaults |
| `auth` | Basic auth pair or `None` to disable inherited basic auth |
| `timeout` | Seconds or `httpx.Timeout` |
| `retry` | [RetryPolicy](retry.md), `AsyncRetrying` or `None` |
| `preprocessors` | Sequence of request processors, appended to client steps |
| `postprocessors` | Sequence of response processors, applied in order |

::: api_call.ApiCall
    options:
      merge_init_into_class: false
      members: [__call__, postprocessors]

Use [PendingCall](pending.md) methods directly on the operation to start an
explicit request. See the [REST guide](../guide/rest.md) for field types
and [processors](processors.md) for converting the response.
