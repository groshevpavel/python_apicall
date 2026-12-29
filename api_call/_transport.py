"""Manage a shared HTTPX session and dispatch prepared requests."""

import asyncio
import ssl

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from contextvars import ContextVar
from http.cookiejar import CookieJar, DefaultCookiePolicy

import httpx

from ._request import prepare_request
from ._retry import Retry, send_with_retry
from ._types import RequestSpec


_CALLS: ContextVar[frozenset[object]] = ContextVar(
    "api_call_active_calls",
    default=frozenset(),
)


class Transport:
    """
    Own a client's connection pool on a single event loop.

    Admission and the start of shutdown have no suspension points. Waiting
    for responses and asynchronous processors leaves other calls free to
    run.
    """

    def __init__(
        self,
        *,
        base_url: httpx.URL,
        verify_ssl: bool | ssl.SSLContext,
        transport: httpx.AsyncBaseTransport | None,
    ) -> None:
        """
        Store settings without opening a session or network connection.
        """

        if not isinstance(verify_ssl, bool | ssl.SSLContext):
            raise TypeError("Expected a boolean or SSLContext")

        self._base = base_url
        self._verify = verify_ssl
        self._transport = transport
        self._session: httpx.AsyncClient | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._active: set[object] = set()
        self._drained = asyncio.Event()
        self._drained.set()
        self._closing: asyncio.Task[None] | None = None

    @property
    def is_closed(self) -> bool:
        """
        Return whether the transport has stopped accepting calls.
        """

        return self._closing is not None

    def check_open(self) -> None:
        """
        Reject registration and execution once shutdown begins.
        """

        if self.is_closed:
            raise RuntimeError("API client is closed")

    def _bind(self) -> None:
        """
        Bind the session to the first event loop that uses it.
        """

        loop = asyncio.get_running_loop()
        if self._loop is None:
            self._loop = loop
        elif self._loop is not loop:
            raise RuntimeError("API client belongs to another event loop")

    @asynccontextmanager
    async def active(self) -> AsyncIterator[None]:
        """
        Track the whole call, including processor awaits and cancellation.
        """

        self.check_open()
        self._bind()
        # Child tasks must never wait for their own parent call.
        marker = object()
        token = _CALLS.set(_CALLS.get() | {marker})
        self._drained.clear()
        self._active.add(marker)
        try:
            yield
        finally:
            _CALLS.reset(token)
            self._active.remove(marker)
            if not self._active:
                self._drained.set()

    def _get_session(self) -> httpx.AsyncClient:
        """
        Create a pool that discards server cookies between operations.
        """

        if self._session is None:
            policy = DefaultCookiePolicy(allowed_domains=())
            self._session = httpx.AsyncClient(
                verify=self._verify,
                transport=self._transport,
                trust_env=False,
                follow_redirects=False,
                cookies=CookieJar(policy=policy),
            )

        return self._session

    async def send(
        self,
        request: RequestSpec,
        *,
        policy: Retry,
    ) -> httpx.Response:
        """
        Buffer bytes for retries and leave external streams untouched.
        """

        session = self._get_session()
        prepared = prepare_request(
            session=session,
            base=self._base,
            spec=request,
        )
        auth = request.auth
        replayable = request.files is None and (
            request.content is None or isinstance(request.content, str | bytes)
        )

        async def send_once() -> httpx.Response:
            """
            Give each attempt an isolated copy of the headers and timeouts.
            """

            outgoing = prepared
            if replayable:
                outgoing = httpx.Request(
                    method=prepared.method,
                    url=prepared.url,
                    headers=prepared.headers.copy(),
                    content=prepared.content,
                    extensions={
                        "timeout": prepared.extensions["timeout"].copy()
                    },
                )

            return await session.send(
                request=outgoing,
                auth=auth,
                follow_redirects=False,
            )

        return await send_with_retry(
            send=send_once,
            method=prepared.method,
            replayable=replayable,
            policy=policy,
        )

    async def _finish(self) -> None:
        """
        Close the transport after the last active call finishes.
        """

        await self._drained.wait()
        if self._session is not None:
            await self._session.aclose()

    async def close(self) -> None:
        """
        Wait for shared shutdown even when another waiter is cancelled.
        """

        if self._closing is not None and self._closing.done():
            self._closing.result()
            return

        self._bind()
        if not self._active.isdisjoint(_CALLS.get()):
            raise RuntimeError("Cannot close a client from its own call")

        if self._closing is None:
            self._closing = asyncio.create_task(coro=self._finish())

        await asyncio.shield(arg=self._closing)
