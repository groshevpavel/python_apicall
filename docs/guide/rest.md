# Call a REST endpoint

Declare the HTTP method and path once. Supply the values that change as
keyword arguments each time you call the operation. The following snippets
use an open [client](client.md) inside an async function.

```python
find = client.get("/users/{user_id}/orders")
response = await find(user_id=42, page=0, status=["new", "paid"])
```

The path becomes `/users/42/orders` under the base URL. The query contains
`page=0&status=new&status=paid`. The order of values in a list is preserved.

## Route the arguments

Path placeholders take their values first. The method controls where the
remaining fields go.

| Method | Remaining fields | Example |
| --- | --- | --- |
| GET, HEAD, OPTIONS, DELETE | URL query | `await find(user_id=42, page=2)` |
| POST, PUT, PATCH | JSON object | `await create(user_id=42, title="Notebook")` |

Path values must be nonempty strings or integers. A slash inside an ID is
encoded as part of the value. The client rejects path traversal, absolute
operation URLs, and embedded query strings.

Query values can be strings, booleans, integers, finite floats, or nonempty
lists of these values. Omit an optional key when it has no value. Passing
`None` or `[]` as a query value raises an error. JSON fields can contain
`None` and empty lists.

## Inspect the response or choose a result

```python
from api_call.processors import after

create = client.post("/users/{user_id}/orders")
created = await create(user_id=42, title="Notebook")

if created.status_code == 409:
    conflict = created.content
else:
    order = after.json(created)
```

REST returns an `httpx.Response` for every status by default. To require
success and decode JSON on every call, define
`create_json = create.postprocessors(after.json)`. The original operation
still returns the full response.

In the short form, `headers`, `timeout`, and `retry` are ordinary data fields.
Use the [request builder](builder.md) for per-call settings or to use a field
in both the path and the body. See also [pagination](../cookbook/pagination.md)
and the [REST reference](../reference/rest.md).
