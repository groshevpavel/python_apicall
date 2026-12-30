# Replace or edit a post

Compare a full PUT with a one-field PATCH on
[JSONPlaceholder](https://jsonplaceholder.typicode.com/).
The service simulates writes, so this example can exercise five REST
methods without changing a real account.

Copy the [complete script](#complete-script) and run it from its directory.

```bash
python jsonplaceholder.py --live
```

One run against the public service produced this output.

```text
User 1 has 10 posts. Created draft 101.
PUT: Published. PATCH: Updated.
DELETE /posts/1 returned HTTP 200.
```

## Choose what goes into the body

The draft ID from POST is useful for inspecting the creation response.
It does not identify a stored resource on this service. The remaining
requests each target the existing fixture at `/posts/1`.

```python
--8<-- "examples/real_apis/jsonplaceholder.py:call"
```

`.path(post_id=1)` fills the URL. The PUT body includes a separate `id`,
the author, the title and the replacement text. The shorter PATCH call
uses the same path placeholder and sends only `{"title": "Updated"}` as JSON.

## Follow the five requests

| Request | What to look for |
| --- | --- |
| `GET /posts?userId=1` | `.params()` sets the filter. Pydantic maps `userId` to `Post.user_id`. |
| `POST /posts` | The short call sends `userId`, `title` and `body` as JSON fields. |
| `PUT /posts/1` | The explicit builder sends the full replacement. |
| `PATCH /posts/1` | The keyword left after filling the path becomes the single field to edit. |
| `DELETE /posts/1` | `after.raise_for_status` checks the raw response. No model is needed. |

The script verifies the user filter and the returned edits. A malformed
post can raise a Pydantic validation error. An unsuccessful status raises
`ApiError`. The `finally` block calls `await client.close()` in either case.

For a service that persists writes, check how it handles an uncertain
outcome before repeating a command. See the [retry rules](../guide/retries.md).

## Complete script

Save this file as `jsonplaceholder.py` or open the [source on GitHub](https://github.com/groshevpavel/python_apicall/blob/main/examples/real_apis/jsonplaceholder.py).

```python
--8<-- "examples/real_apis/jsonplaceholder.py"
```
