"""Client settings and factories for reusable operations."""

import inspect
import ssl

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from types import TracebackType
from typing import Self, TypedDict, Unpack, overload

import httpx

from ._call import ApiCall, GraphQLBuildCall, GraphQLCall, P
from ._graphql import PayloadProvider, check_headers
from ._operation import Operation
from ._processors import A, AsyncStep, B, Prepare, Processor, Step, U, checked
from ._response import GraphQLResult
from ._retry import Retry, freeze_retry
from ._transport import Transport
from ._types import UNSET, Auth, HeaderInput, Timeout, Unset
from .utils import base_info, copy_timeout, path_fields, sanitize_headers


class _Options(TypedDict, total=False):
    """
    Registration options shared by the operation factories.
    """

    headers: HeaderInput | None
    auth: Auth
    timeout: Timeout
    retry: Retry
    preprocessors: Sequence[Prepare]


@dataclass(
    slots=True,
    frozen=True,
    repr=False,
)
class _RestFactory:
    """
    Expose a common factory signature for every supported HTTP method.
    """

    client: "ApiClient"
    method: str

    @overload
    def __call__(
        self,
        path: str = "",
        *,
        postprocessors: tuple[()] = (),
        **options: Unpack[_Options],
    ) -> ApiCall[httpx.Response]:
        """
        Return the original HTTPX response when no processors are set.
        """

        ...

    @overload
    def __call__(
        self,
        path: str = "",
        *,
        postprocessors: tuple[AsyncStep[httpx.Response, U]],
        **options: Unpack[_Options],
    ) -> ApiCall[U]:
        """
        Infer the awaited result of one asynchronous step.
        """

        ...

    @overload
    def __call__(
        self,
        path: str = "",
        *,
        postprocessors: tuple[Step[httpx.Response, U]],
        **options: Unpack[_Options],
    ) -> ApiCall[U]:
        """
        Infer the result of one step.
        """

        ...

    @overload
    def __call__(
        self,
        path: str = "",
        *,
        postprocessors: tuple[Step[httpx.Response, A], AsyncStep[A, U]],
        **options: Unpack[_Options],
    ) -> ApiCall[U]:
        """
        Infer the result of two steps ending in an asynchronous step.
        """

        ...

    @overload
    def __call__(
        self,
        path: str = "",
        *,
        postprocessors: tuple[Step[httpx.Response, A], Step[A, U]],
        **options: Unpack[_Options],
    ) -> ApiCall[U]:
        """
        Infer the result of two steps.
        """

        ...

    @overload
    def __call__(
        self,
        path: str = "",
        *,
        postprocessors: tuple[
            Step[httpx.Response, A], Step[A, B], AsyncStep[B, U]
        ],
        **options: Unpack[_Options],
    ) -> ApiCall[U]:
        """
        Infer the result of three steps ending in an asynchronous step.
        """

        ...

    @overload
    def __call__(
        self,
        path: str = "",
        *,
        postprocessors: tuple[Step[httpx.Response, A], Step[A, B], Step[B, U]],
        **options: Unpack[_Options],
    ) -> ApiCall[U]:
        """
        Infer the result of three steps.
        """

        ...

    @overload
    def __call__(
        self,
        path: str = "",
        *,
        postprocessors: Sequence[Processor],
        **options: Unpack[_Options],
    ) -> ApiCall[object]:
        """
        Leave the output of a dynamic pipeline for the caller to narrow.
        """

        ...

    def __call__(
        self,
        path: str = "",
        *,
        headers: HeaderInput | None = None,
        auth: Auth | Unset = UNSET,
        timeout: Timeout | Unset = UNSET,
        retry: Retry | Unset = UNSET,
        preprocessors: Sequence[Prepare] = (),
        postprocessors: Sequence[Processor] = (),
    ) -> ApiCall[object]:
        """
        Define a REST operation without opening a connection.
        """

        operation = self.client._register(
            method=self.method,
            path=path,
            headers=headers,
            auth=auth,
            timeout=timeout,
            retry=retry,
            preprocessors=preprocessors,
            postprocessors=postprocessors,
        )
        return ApiCall(_operation=operation)


class ApiClient:
    """
    Share an HTTPX session across operations for one service.

    Pass an absolute HTTP or HTTPS base URL, optionally including a path
    prefix. The default name uses its host and any nonstandard port. Keep
    one client per event loop and authentication context.

    The first request opens the session. Use the async context manager or
    await `close()` once at shutdown.
    """

    def __init__(
        self,
        base_url: str,
        *,
        client_name: str | None = None,
        headers: HeaderInput | None = None,
        auth: Auth = None,
        timeout: Timeout = 60,
        retry: Retry = None,
        preprocessors: Sequence[Prepare] = (),
        verify_ssl: bool | ssl.SSLContext = True,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        """
        Store the client configuration and defer session creation.
        """

        url, default_name = base_info(base_url)
        if client_name is not None and not client_name.strip():
            raise ValueError("Expected a non-empty client name")

        self.client_name = client_name or default_name
        self._headers = sanitize_headers(headers)
        self._auth = auth
        self._timeout = copy_timeout(timeout)
        self._retry = freeze_retry(retry)
        self._before = checked(steps=preprocessors)
        self._transport = Transport(
            base_url=url,
            verify_ssl=verify_ssl,
            transport=transport,
        )

        self.get = _RestFactory(
            client=self,
            method="GET",
        )
        self.head = _RestFactory(
            client=self,
            method="HEAD",
        )
        self.options = _RestFactory(
            client=self,
            method="OPTIONS",
        )
        self.delete = _RestFactory(
            client=self,
            method="DELETE",
        )
        self.post = _RestFactory(
            client=self,
            method="POST",
        )
        self.put = _RestFactory(
            client=self,
            method="PUT",
        )
        self.patch = _RestFactory(
            client=self,
            method="PATCH",
        )

    @property
    def is_closed(self) -> bool:
        """
        Return whether the client has stopped accepting new calls.
        """

        return self._transport.is_closed

    async def close(self) -> None:
        """
        Wait for active calls to finish, then close the shared HTTPX
        session.
        """

        await self._transport.close()

    async def __aenter__(self) -> Self:
        """
        Enter the context without opening the session.
        """

        self._transport.check_open()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """
        Close the client even when application code raises an exception.
        """

        await self.close()

    def _register(
        self,
        *,
        method: str,
        path: str,
        postprocessors: Sequence[Processor],
        document: str | None = None,
        operation_name: str | None = None,
        build: Callable[..., PayloadProvider] | None = None,
        headers: HeaderInput | None = None,
        auth: Auth | Unset = UNSET,
        timeout: Timeout | Unset = UNSET,
        retry: Retry | Unset = UNSET,
        preprocessors: Sequence[Prepare] = (),
    ) -> Operation:
        """
        Merge the two levels of settings and enforce protocol constraints.
        """

        self._transport.check_open()
        placeholders = path_fields(path)
        local = sanitize_headers(headers)
        if document is not None or build is not None:
            if placeholders:
                raise ValueError("Expected a static GraphQL path")
            check_headers(
                headers=self._headers,
                required=False,
            )
            check_headers(
                headers=local,
                required=False,
            )

        merged = self._headers.copy()
        merged.update(headers=local)

        return Operation(
            transport=self._transport,
            method=method,
            path=path,
            placeholders=placeholders,
            headers=merged,
            auth=self._auth if isinstance(auth, Unset) else auth,
            timeout=self._timeout
            if isinstance(timeout, Unset)
            else copy_timeout(timeout),
            retry=self._retry
            if isinstance(retry, Unset)
            else freeze_retry(retry),
            before=self._before + checked(steps=preprocessors),
            after=checked(steps=postprocessors),
            document=document,
            operation_name=operation_name,
            build=build,
        )

    @overload
    def graphql(
        self,
        *,
        document: str,
        operation_name: str | None = None,
        path: str = "/graphql",
        postprocessors: tuple[()] = (),
        **options: Unpack[_Options],
    ) -> GraphQLCall[GraphQLResult]:
        """
        Return a GraphQLResult when no response processors are set.
        """

        ...

    @overload
    def graphql(
        self,
        *,
        document: str,
        operation_name: str | None = None,
        path: str = "/graphql",
        postprocessors: tuple[AsyncStep[GraphQLResult, U]],
        **options: Unpack[_Options],
    ) -> GraphQLCall[U]:
        """
        Infer the awaited result of one asynchronous step.
        """

        ...

    @overload
    def graphql(
        self,
        *,
        document: str,
        operation_name: str | None = None,
        path: str = "/graphql",
        postprocessors: tuple[Step[GraphQLResult, U]],
        **options: Unpack[_Options],
    ) -> GraphQLCall[U]:
        """
        Infer the result of one step.
        """

        ...

    @overload
    def graphql(
        self,
        *,
        document: str,
        operation_name: str | None = None,
        path: str = "/graphql",
        postprocessors: tuple[Step[GraphQLResult, A], AsyncStep[A, U]],
        **options: Unpack[_Options],
    ) -> GraphQLCall[U]:
        """
        Infer the result of two steps ending in an asynchronous step.
        """

        ...

    @overload
    def graphql(
        self,
        *,
        document: str,
        operation_name: str | None = None,
        path: str = "/graphql",
        postprocessors: tuple[Step[GraphQLResult, A], Step[A, U]],
        **options: Unpack[_Options],
    ) -> GraphQLCall[U]:
        """
        Infer the result of two steps.
        """

        ...

    @overload
    def graphql(
        self,
        *,
        document: str,
        operation_name: str | None = None,
        path: str = "/graphql",
        postprocessors: tuple[
            Step[GraphQLResult, A], Step[A, B], AsyncStep[B, U]
        ],
        **options: Unpack[_Options],
    ) -> GraphQLCall[U]:
        """
        Infer the result of three steps ending in an asynchronous step.
        """

        ...

    @overload
    def graphql(
        self,
        *,
        document: str,
        operation_name: str | None = None,
        path: str = "/graphql",
        postprocessors: tuple[Step[GraphQLResult, A], Step[A, B], Step[B, U]],
        **options: Unpack[_Options],
    ) -> GraphQLCall[U]:
        """
        Infer the result of three steps.
        """

        ...

    @overload
    def graphql(
        self,
        *,
        document: str,
        operation_name: str | None = None,
        path: str = "/graphql",
        postprocessors: Sequence[Processor],
        **options: Unpack[_Options],
    ) -> GraphQLCall[object]:
        """
        Leave the output of a dynamic pipeline for the caller to narrow.
        """

        ...

    @overload
    def graphql(
        self,
        *,
        build: Callable[P, PayloadProvider],
        path: str = "/graphql",
        postprocessors: tuple[()] = (),
        **options: Unpack[_Options],
    ) -> GraphQLBuildCall[GraphQLResult, P]:
        """
        Return a GraphQLResult when no response processors are set.
        """

        ...

    @overload
    def graphql(
        self,
        *,
        build: Callable[P, PayloadProvider],
        path: str = "/graphql",
        postprocessors: tuple[AsyncStep[GraphQLResult, U]],
        **options: Unpack[_Options],
    ) -> GraphQLBuildCall[U, P]:
        """
        Infer the awaited result of one asynchronous step.
        """

        ...

    @overload
    def graphql(
        self,
        *,
        build: Callable[P, PayloadProvider],
        path: str = "/graphql",
        postprocessors: tuple[Step[GraphQLResult, U]],
        **options: Unpack[_Options],
    ) -> GraphQLBuildCall[U, P]:
        """
        Infer the result of one step.
        """

        ...

    @overload
    def graphql(
        self,
        *,
        build: Callable[P, PayloadProvider],
        path: str = "/graphql",
        postprocessors: tuple[Step[GraphQLResult, A], AsyncStep[A, U]],
        **options: Unpack[_Options],
    ) -> GraphQLBuildCall[U, P]:
        """
        Infer the result of two steps ending in an asynchronous step.
        """

        ...

    @overload
    def graphql(
        self,
        *,
        build: Callable[P, PayloadProvider],
        path: str = "/graphql",
        postprocessors: tuple[Step[GraphQLResult, A], Step[A, U]],
        **options: Unpack[_Options],
    ) -> GraphQLBuildCall[U, P]:
        """
        Infer the result of two steps.
        """

        ...

    @overload
    def graphql(
        self,
        *,
        build: Callable[P, PayloadProvider],
        path: str = "/graphql",
        postprocessors: tuple[
            Step[GraphQLResult, A], Step[A, B], AsyncStep[B, U]
        ],
        **options: Unpack[_Options],
    ) -> GraphQLBuildCall[U, P]:
        """
        Infer the result of three steps ending in an asynchronous step.
        """

        ...

    @overload
    def graphql(
        self,
        *,
        build: Callable[P, PayloadProvider],
        path: str = "/graphql",
        postprocessors: tuple[Step[GraphQLResult, A], Step[A, B], Step[B, U]],
        **options: Unpack[_Options],
    ) -> GraphQLBuildCall[U, P]:
        """
        Infer the result of three steps.
        """

        ...

    @overload
    def graphql(
        self,
        *,
        build: Callable[P, PayloadProvider],
        path: str = "/graphql",
        postprocessors: Sequence[Processor],
        **options: Unpack[_Options],
    ) -> GraphQLBuildCall[object, P]:
        """
        Leave the output of a dynamic pipeline for the caller to narrow.
        """

        ...

    def graphql(
        self,
        *,
        document: str | None = None,
        operation_name: str | None = None,
        build: Callable[..., PayloadProvider] | None = None,
        path: str = "/graphql",
        headers: HeaderInput | None = None,
        auth: Auth | Unset = UNSET,
        timeout: Timeout | Unset = UNSET,
        retry: Retry | Unset = UNSET,
        preprocessors: Sequence[Prepare] = (),
        postprocessors: Sequence[Processor] = (),
    ) -> GraphQLCall[object] | GraphQLBuildCall[object, ...]:
        """
        Define an operation using either a document or a synchronous
        builder.

        For a document, pass variables as keyword arguments to the
        operation. For a builder, pass its keyword arguments instead. The
        builder runs only when the call starts and must return an object
        with a `.payload` mapping.
        """

        if build is None:
            if not isinstance(document, str) or not document.strip():
                raise ValueError("Expected a non-empty GraphQL document")
            if operation_name is not None and (
                not isinstance(operation_name, str)
                or not operation_name.strip()
            ):
                raise ValueError("Expected a non-empty GraphQL operation name")
        elif document is not None or operation_name is not None:
            raise ValueError("Conflicting GraphQL sources")
        elif (
            not callable(build)
            or inspect.iscoroutinefunction(obj=build)
            or inspect.iscoroutinefunction(obj=type(build).__call__)
        ):
            raise ValueError("Expected a synchronous GraphQL builder")

        operation = self._register(
            method="POST",
            path=path,
            headers=headers,
            auth=auth,
            timeout=timeout,
            retry=retry,
            preprocessors=preprocessors,
            postprocessors=postprocessors,
            document=document,
            operation_name=operation_name,
            build=build,
        )
        if build is not None:
            return GraphQLBuildCall(_operation=operation)

        return GraphQLCall(_operation=operation)
