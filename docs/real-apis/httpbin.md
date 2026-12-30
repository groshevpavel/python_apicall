# Verify a form and a file upload

Use [httpbin](https://httpbin.org/) to check what arrived at an HTTP server.
The same POST operation sends three different bodies. The script compares
the echoed fields with the original values and prints only a summary.

Copy the [complete script](#complete-script) and run it from its directory.

```bash
python httpbin.py --live
```

A successful run looks like this.

```text
HEAD 200, OPTIONS 200
Verified Basic auth, form, CSV and text.
```

## Send the same operation three ways

The CSV is a string in memory. `.files()` takes a filename, bytes and a media
type. No files are read from your computer.

```python
--8<-- "examples/real_apis/httpbin.py:call"
```

| Builder | Body sent | Field checked in the response |
| --- | --- | --- |
| `.form(language="Python")` | URL-encoded fields | `form.language` |
| `.form(...).files(...)` | Multipart with a role and an in-memory CSV | `form.role` and `files.file` |
| `.headers(...).content("Sample")` | Plain text with an explicit media type | `data` |

The helper `read_echo` calls `after.json` and checks for a JSON object.
The script raises `ValueError` if the echoed values differ. HTTP status errors
raise `ApiError` before any body comparisons.

## Keep authentication scoped to one call

The first two requests use HEAD and OPTIONS. `after.raise_for_status`
checks their status without decoding a body. The next request uses
`.auth(("demo", "demo"))` for a public Basic auth test. The three
POST requests carry no Basic credentials.

The demo username and password also appear in httpbin's URL. Keep these
fixed public values. Never substitute real credentials, private files or
customer data in an echo service.

`before.headers` supplies a default `Accept` header. `before.request_id`
adds an ID to each request. An intermediary may remove headers, so the
[offline tests](index.md#reproduce-failures-offline) check the outgoing IDs
directly. The script never prints the echoed headers or IP address.

For a file-like object, see the [upload recipe](../cookbook/uploads.md).

## Complete script

Save this file as `httpbin.py` or open the [source on GitHub](https://github.com/groshevpavel/python_apicall/blob/main/examples/real_apis/httpbin.py).

```python
--8<-- "examples/real_apis/httpbin.py"
```
