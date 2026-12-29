# Upload a file with form fields

Use `.form(...)` for ordinary fields and `.files(...)` for file parts.
Keep the file open through the entire `await`. HTTPX generates the
multipart boundary and the matching `Content-Type` header.

```python
upload = client.post("/imports")
with open("orders.csv", "rb") as stream:
    response = await upload.form(region="west").files(
        file=("orders.csv", stream, "text/csv"),
    )
```

Here `file` is the field name the service expects. The tuple gives the
filename, binary stream, and media type. For an endpoint that accepts raw
bytes, use `.content(data)`. JSON bodies and multipart fields cannot share
one request.

## Inspect the multipart request offline

The following example uses an in-memory CSV and verifies both parts of the
outgoing request. It runs without a local file or a server.

```python
--8<-- "examples/uploads.py"
```

## Protect single-use data

File uploads and async byte streams bypass automatic retries. If two
branches inherit the same open stream, only one can run. Open a fresh
stream for each independent upload and close it in application code.

When a connection drops during an upload, check whether the server created
the import before trying again. See [request bodies](../guide/builder.md)
and [retry rules](../guide/retries.md).
