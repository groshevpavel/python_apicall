# Build a request step by step

Use explicit steps when the same name belongs in two places, when you need
a non-object body, or when you want to configure a single call. Start with
an operation on an open [client](client.md).

```python
create = client.post("/users/{user_id}/orders")
pending = (
    create.path(user_id=42)
    .params(validate=True)
    .body({"user_id": 7, "title": "Notebook"})
    .headers({"X-Region": "west"})
    .timeout(5)
)
response = await pending
```

The URL identifies user 42. The JSON body contains `"user_id": 7`. The
request goes out only at `await`. You can put independent steps in any order.
Supplying a key twice in the same place raises an error.

## Pick the body format

| Wire format | Step |
| --- | --- |
| JSON object | `.body(title="Notebook")` or `.body(payload)` |
| JSON array or null | `.body([1, 2])` or `.body(None)` |
| Empty object or zero bytes | `.body()` or `.content(b"")` |
| URL-encoded fields | `.form(tag="new")` |
| Multipart | `.form(tag="new").files(file=("a.txt", b"data"))` |
| Raw text, bytes, or async byte stream | `.content(value)` |

Choose one format. Only form fields and files can share a body. For the
operation above, `await create(user_id=42)` sends `{}`. The explicit form
`await create.path(user_id=42)` sends no body.

## Extend one call

A short call already supplies the path and its default data fields.
You can still add headers, auth, timeouts, retries, and processors. For
POST, PUT, and PATCH, you can also add query parameters.

```python
draft = create(user_id=42, title="Notebook")
response = await draft.params(validate=True).retry(None)
```

Each step creates a new `PendingCall` branch. The original branch remains
available, so awaiting `draft` as well would create a second order request.
Once a branch starts, running or modifying it again raises `RuntimeError`.

If branches share an open file or an async byte stream, only one of them
can run. You can reuse immutable bytes across branches, including the
`b"data"` file part above. The client never retries a
[multipart upload](../cookbook/uploads.md), even when all parts are bytes.

Use `.variables(...)` for a [GraphQL document](graphql.md) and
`.arguments(...)` for a [query builder](../cookbook/graphql-builders.md).
See the [PendingCall reference](../reference/pending.md) for the full list of steps.

Type hints expose the available building blocks. The client also checks the
combination at runtime. For example, a GraphQL operation rejects REST body
steps even if your editor suggests them on a pending call.
