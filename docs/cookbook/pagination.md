# Follow cursor pagination

Declare one GET operation and reuse it for each page. Fetch the first page
with `await get_page()`. Pass the server's next cursor unchanged to
`await get_page(cursor=cursor)`. Omitting the first cursor matters because
a query parameter with value `None` is invalid.

## Define the stopping condition

This endpoint returns an array of order IDs and an optional `next_cursor`.
A missing or null cursor marks the final page. A repeated cursor indicates
a loop, so the example raises an error before requesting that page again.

```python
--8<-- "examples/pagination.py"
```

The first page supplies `041` and `042`. The second request uses
`cursor=page-two` and adds `043`. String IDs preserve leading zeros.

For large exports, process each page as it arrives. If a service can keep
returning new cursors indefinitely, add a page limit or an
[overall deadline](../guide/timeouts.md). Fetch dependent pages in order.
You can [process independent items concurrently](concurrency.md) within
a page.

See [REST query parameters](../guide/rest.md) and
[response models](../guide/pydantic.md).
