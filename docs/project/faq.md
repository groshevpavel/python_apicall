# Frequently asked questions

## Do I need a context manager for every call?

No. Reuse a client and its operations. Either open one context around the
whole batch or call `await client.close()` at application shutdown. The
[FastAPI example](../cookbook/fastapi.md) demonstrates the latter lifecycle
using a single context in the lifespan handler.

## Why did a GET return a 404 without raising?

Raw REST operations return the HTTPX response. Add `.after(after.raise_for_status)`
to require a 2xx status or use `after.as_model(Order)` to check the status,
decode JSON and validate a model. See [error handling](../guide/errors.md).

## How do I send a JSON field called timeout?

With a POST operation, `await create(timeout=10)` sends a JSON field.
`await create.body(timeout=10).timeout(5)` sends the same field and
sets a five-second HTTPX timeout for that call.

## Can I pass GraphQL variables as keywords?

Yes. `await orders(userId=42)` supplies one variable. For a dictionary use
`await orders.variables(values)`. The short form `orders(variables=values)`
binds a variable literally named `variables`. See [GraphQL operations](../guide/graphql.md).

## Does require_data send another request?

No. It checks the existing result and returns its data mapping if there
are no errors and data is available. If only some fields succeeded,
catch `GraphQLError` or read the [result](../reference/graphql.md) directly.

## Why was there only one attempt?

The default policy sends once. With retries enabled, the operation must
also pass method, body, failure and time checks. Start with the
[eligibility table](../guide/retries.md).

## Can I use my own GraphQL builder?

Yes. Provide a synchronous callable returning an object with a `.payload`
mapping. The [builder recipe](../cookbook/graphql-builders.md) uses a local
class and needs no additional packages.
