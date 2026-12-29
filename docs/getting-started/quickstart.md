# Quick start

Read the same order through REST and GraphQL. A local HTTPX transport
stands in for the service, so you can run the example without credentials.

## Run it

After [installation](installation.md), run this command from the checkout.

```bash
uv run python examples/quickstart.py
```

Expected output

```text
REST and GraphQL returned order 042
```

## Follow the calls

1. The client sets a common URL and applies `add_region` to both requests.
2. `get_order(order_id=42)` fills in the REST path. The response is validated
   against `Order`, whose string ID preserves the leading zero.
3. `get_orders(userId=42)` binds a GraphQL variable. The processors check for
   field errors, select `orders` and validate the list.
4. Both requests share one client. Leaving the block closes the session once.

## Complete example

```python title="examples/quickstart.py"
--8<-- "examples/quickstart.py"
```

## Connect your own API

Remove `respond` and the `transport` argument, set the service URL and adapt
the paths, query and model to the upstream schema. Add [authentication](../guide/authentication.md)
if needed. If your application already has a shutdown hook, use
[`await client.close()`](../guide/lifecycle.md) there.

Next, try a [POST with a JSON body](../guide/builder.md) or inspect a
[partial GraphQL result](../guide/errors.md).
