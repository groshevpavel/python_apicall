# Authenticate requests

Choose one authentication method per request. Scope credentials to the
service and identity that own them. Use HTTPS for requests with credentials.

## Bearer tokens

Pass a zero-argument token provider to `before.bearer`. It can return a
token immediately or return an awaitable. For example, an application that
reads a service token from its environment can configure one operation on
an open [client](client.md).

```python
import os

from api_call.processors import before


def read_token() -> str:
    return os.environ["ORDERS_TOKEN"]


get_order = client.get("/orders/{order_id}").preprocessors(
    before.bearer(read_token),
)
order = await get_order(order_id=42)
```

Return the token alone. The processor adds `Bearer` and a space. It rejects
empty tokens, whitespace, control characters, and non-ASCII characters.
The provider runs once per logical call, so any retries use the same token.

To apply the provider to every operation, set
`preprocessors=(before.bearer(read_token),)` on the client. A call cannot
remove an inherited processor. Keep the provider on selected operations if
the same service also has anonymous endpoints.

## Basic authentication

Use `auth=(username, password)` on the client or operation. A call can
override the pair with `.auth((username, password))` or clear inherited
Basic credentials with `.auth(None)`. This leaves any explicit headers and
processors in place.

Combining Basic auth with an `Authorization` header raises an error.
`before.bearer` also rejects either source of existing credentials. Keep
tokens and authorization headers out of logs, including HTTPX debug output.

## Try an asynchronous provider

This offline example checks the outgoing headers with a local transport.

```python
--8<-- "examples/authentication.py"
```

For expiring credentials, see [Refresh tokens](../cookbook/token-refresh.md).
For header defaults and request IDs, see [Processors](processors.md).
