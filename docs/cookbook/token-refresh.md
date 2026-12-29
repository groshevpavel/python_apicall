# Refresh a bearer token before it expires

Give `before.bearer` a zero-argument provider that reads the current
token. The client calls it once per logical request. An application with a
token store can pass the store's async lookup method directly.

If fetching a token is expensive, cache it per identity and protect the
refresh with an `asyncio.Lock`. Recheck the expiry after taking the lock
so concurrent callers can reuse the token the first caller obtained.

## Cache one credential

This example expects an async function that returns a token and its
remaining lifetime in seconds. The provider refreshes a little early and
uses a monotonic clock for elapsed time.

```python
import asyncio
import math
from collections.abc import Awaitable, Callable
from time import monotonic

from api_call.processors import before


class TokenProvider:
    def __init__(
        self, fetch: Callable[[], Awaitable[tuple[str, float]]]
    ) -> None:
        self.fetch = fetch
        self.lock = asyncio.Lock()
        self.token = ""
        self.refresh_at = 0.0

    async def __call__(self) -> str:
        async with self.lock:
            now = monotonic()
            if not self.token or now >= self.refresh_at:
                token, lifetime = await self.fetch()
                if not math.isfinite(lifetime) or lifetime <= 0:
                    raise ValueError("Invalid token lifetime")
                margin = min(30.0, lifetime / 5)
                refresh_at = now + lifetime - margin
                if refresh_at <= monotonic():
                    raise RuntimeError("Token expired during refresh")
                self.token = token
                self.refresh_at = refresh_at
            return self.token
```

Create one provider for a service identity and reuse it across calls.
Here `fetch_token` is the application's async token exchange and `client`
is an open [API client](../guide/client.md).

```python
provider = TokenProvider(fetch_token)
profile = client.get("/profile").preprocessors(before.bearer(provider))
response = await profile()
```

Keep the token exchange outside this processor chain to prevent recursion.
Set a deadline on the exchange. If it raises, the protected request never
goes out. Keep credentials and token responses out of logs.

## Handle revocation

Retries of a single call reuse its prepared headers. HTTP 401 does not
trigger an automatic refresh. If a token is revoked, have the application
invalidate the affected credential and decide whether the operation is
safe to repeat. Keep separate providers for different identities.

See the [authentication example](../guide/authentication.md) for a
runnable token change and [retry rules](../guide/retries.md) for replay
restrictions.
