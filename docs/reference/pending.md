# Per-call methods

An operation is reusable. Calling it, or starting with a request step such as
`.path(...)`, creates a pending call. `await pending` and `await pending.run()`
execute the same branch. Run it once.

The arguments to `.auth(...)`, `.timeout(...)`, `.retry(...)`, and
`.content(...)` are positional-only. For example, use `.timeout(5)`.
In `.body(value)`, the positional argument supplies the entire JSON body.
Keyword arguments create fields, so `.body(42)` sends `42` and
`.body(value=42)` sends `{"value": 42}`.

::: api_call.PendingCall
    options:
      merge_init_into_class: false
      members: [run, headers, auth, timeout, retry, preprocessors, postprocessors, path, params, body, content, form, files, variables, arguments]
      inherited_members: [headers, auth, timeout, retry, preprocessors, path, params, body, content, form, files, variables, arguments]

## Available steps

| Applies to | Methods |
| --- | --- |
| Every call | `.headers()`, `.auth()`, `.timeout()`, `.retry()` |
| Processor pipeline | `.preprocessors()` or `.before()`, `.postprocessors()` or `.after()` |
| REST | `.path()`, `.params()`, `.body()`, `.form()`, `.files()`, `.content()` |
| GraphQL document | `.variables()` |
| GraphQL builder | `.arguments()` |

Each configuration step returns a new branch. Save or await the result.
See [Catch discarded calls with mypy](../guide/builder.md#catch-discarded-calls-with-mypy)
to detect a standalone `request.retry(None)` that leaves `request` unchanged.

A short call already supplies the path and the method's default data
channel, even if the data is empty.

If sibling branches inherit the same open file or async byte stream, only
one can run. Separate branches can reuse immutable bytes, including bytes
in a file part. Multipart requests are never retried.

See the [request builder](../guide/builder.md) for allowed combinations.
