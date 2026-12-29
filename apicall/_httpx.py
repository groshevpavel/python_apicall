import asyncio
import inspect
import logging
import random
import time
import typing as t

from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from types import TracebackType

import httpx

from . import APICALL_LOGGER_NAME, utils
from ._types import (
    ApiRequestParams,
    Auth,
    Cert,
    JsonData,
    Middleware,
    Middlewares,
    PathParams,
    Pipeline,
    ProcessorHandler,
    QueryParams,
    RetryConfig,
    T,
    VerifyTypes,
)


logger = logging.getLogger(f"{APICALL_LOGGER_NAME}.httpx")


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    """Bounded retry policy for idempotent HTTP requests."""

    max_attempts: int = 1
    backoff_factor: float = 0.0
    max_backoff: float = 30.0
    jitter: float = 0.0
    max_elapsed: float | None = None
    retry_methods: frozenset[str] = frozenset({"GET", "HEAD", "OPTIONS", "PUT", "DELETE"})
    retry_status_codes: frozenset[int] = frozenset({408, 425, 429, 500, 502, 503, 504})
    retry_exceptions: tuple[type[BaseException], ...] = (httpx.TransportError,)

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        if self.backoff_factor < 0:
            raise ValueError("backoff_factor must be non-negative")
        if self.max_backoff < 0:
            raise ValueError("max_backoff must be non-negative")
        if self.jitter < 0:
            raise ValueError("jitter must be non-negative")
        if self.max_elapsed is not None and self.max_elapsed < 0:
            raise ValueError("max_elapsed must be non-negative")

    @classmethod
    def from_legacy(cls, config: RetryConfig | None) -> "RetryPolicy | None":
        """Translate the old dictionary configuration when it is supplied."""

        if not config:
            return None
        return cls(
            max_attempts=int(config.get("total", config.get("max_attempts", 1))),
            backoff_factor=float(config.get("backoff_factor", 0)),
        )

    def delay(self, attempt: int) -> float:
        exponential = min(self.max_backoff, self.backoff_factor * (2 ** (attempt - 1)))
        return float(exponential + (random.uniform(0, self.jitter) if self.jitter else 0))

    def retry_after(self, response: httpx.Response) -> float:
        value = response.headers.get("retry-after")
        if value is None:
            return 0.0
        try:
            return max(0.0, float(value))
        except ValueError:
            try:
                retry_at = float(parsedate_to_datetime(value).timestamp())
            except (TypeError, ValueError, OverflowError):
                return 0.0
            return max(0.0, retry_at - time.time())


def handler_factory(
    handler: ProcessorHandler,
    middleware: Middleware,
) -> t.Any:
    """Build one link in the asynchronous pre/postprocessor pipeline."""

    async def handle(request_params: ApiRequestParams) -> t.Any:
        logger.debug(
            "Middleware `%s` called with handler `%s`",
            middleware,
            handler,
        )
        result = middleware(request_params, handler)
        if inspect.isawaitable(result):
            return await result
        return result

    return handle


class AsyncHttpClient:
    """Async wrapper for API methods of an arbitrary HTTP service."""

    def __init__(  # noqa: PLR0913
        self,
        url: str,
        login: str | None = None,
        password: str | None = None,
        auth: Auth | None = None,
        headers: t.Mapping[str, str] | None = None,
        verify_ssl: VerifyTypes = True,
        timeout: float = 60,
        cert: Cert | None = None,
        retry_config: RetryConfig | None = None,
        retry_policy: RetryPolicy | None = None,
        **session_params: t.Any,
    ) -> None:
        self._url = url
        self._login = login
        self._timeout = timeout
        self._session_params = session_params
        self._retry_policy = retry_policy or RetryPolicy.from_legacy(retry_config)

        if auth is not None:
            self._login = auth[0]
        elif login is not None and password is not None:
            auth = (login, password)

        self._session: httpx.AsyncClient | None = self._prepare_session(
            auth=auth,
            headers=headers,
            verify_ssl=verify_ssl,
            cert=cert,
        )

    def __repr__(self) -> str:
        return (
            f'AsyncHttpClient(url="{self._url}", login="{self._login}", password="*****", '
            f"timeout={self._timeout}, session={self._session})"
        )

    def __enter__(self) -> t.Never:
        raise TypeError("AsyncHttpClient must be used with async with")

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> t.Never:
        raise TypeError("AsyncHttpClient must be used with async with")

    async def __aenter__(self) -> "AsyncHttpClient":
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.close()

    async def close(self) -> None:
        if self._session is not None:
            await self._session.aclose()
        self._session = None

    def _prepare_session(
        self,
        auth: Auth | None,
        headers: t.Any,
        verify_ssl: VerifyTypes,
        cert: Cert | None,
    ) -> httpx.AsyncClient:
        self._verify_ssl = verify_ssl

        return httpx.AsyncClient(
            base_url=self._url,
            auth=auth,
            cert=t.cast(t.Any, cert),
            headers=headers,
            timeout=self._timeout,
            verify=verify_ssl,
            **self._session_params,
        )

    async def _call_once(
        self,
        *,
        path: str,
        method: str,
        data: httpx._types.RequestData | None,
        json: t.Any,
        content: httpx._types.RequestContent | None,
        params: QueryParams | None,
        headers: t.Mapping[str, str] | None,
        auth: t.Any,
        files: httpx._types.RequestFiles | None,
        timeout: float | None,
    ) -> httpx.Response:
        url = utils.compose_url(self._url, path)
        request_timeout = timeout if timeout is not None else self._timeout

        logger.debug(
            "REQUEST: %s %s; params: %r; headers: %r; data_type: %s; has_files: %s",
            method,
            url,
            params,
            headers,
            type(data).__name__ if data is not None else None,
            files is not None,
        )

        if self._session is None:
            raise RuntimeError("HTTP client is closed")

        response = await self._session.request(
            url=url,
            method=method,
            data=data,
            json=json,
            content=content,
            headers=headers,
            params=params,
            files=files,
            timeout=request_timeout,
            auth=auth,
        )

        logger.debug(
            "RESPONSE: [%s] %s %s; response_headers: %r; content_length: %s",
            response.status_code,
            response.request.method,
            response.request.url,
            response.headers,
            len(response.content),
        )
        return response

    async def _call_with_retry(
        self,
        *,
        method: str,
        request_kwargs: dict[str, t.Any],
    ) -> httpx.Response:
        policy = self._retry_policy
        if policy is None:
            return await self._call_once(**request_kwargs)

        started_at = time.monotonic()
        for attempt in range(1, policy.max_attempts + 1):
            try:
                response = await self._call_once(**request_kwargs)
            except policy.retry_exceptions:
                if method not in policy.retry_methods or attempt == policy.max_attempts:
                    raise
                delay = policy.delay(attempt)
                await self._sleep_before_retry(policy, started_at, delay)
                continue

            should_retry = method in policy.retry_methods and response.status_code in policy.retry_status_codes
            if not should_retry or attempt == policy.max_attempts:
                return response

            delay = max(policy.delay(attempt), policy.retry_after(response))
            await response.aclose()
            await self._sleep_before_retry(policy, started_at, delay)

        raise AssertionError("retry loop exited without returning or raising")

    @staticmethod
    async def _sleep_before_retry(policy: RetryPolicy, started_at: float, delay: float) -> None:
        if policy.max_elapsed is not None:
            remaining = policy.max_elapsed - (time.monotonic() - started_at)
            if remaining <= 0:
                raise TimeoutError("retry policy max_elapsed was exceeded")
            delay = min(delay, remaining)
        if delay > 0:
            await asyncio.sleep(delay)

    async def call(  # noqa: PLR0913
        self,
        path: str = "",
        method: str = "GET",
        data: httpx._types.RequestData | None = None,
        json: t.Any = None,
        content: httpx._types.RequestContent | None = None,
        params: QueryParams | None = None,
        headers: t.Mapping[str, str] | None = None,
        auth: t.Any = httpx.USE_CLIENT_DEFAULT,
        files: httpx._types.RequestFiles | None = None,
        timeout: float | None = None,
    ) -> httpx.Response:
        request_kwargs = {
            "path": path,
            "method": method.upper(),
            "data": data,
            "json": json,
            "content": content,
            "params": params,
            "headers": headers,
            "auth": auth,
            "files": files,
            "timeout": timeout,
        }
        return await self._call_with_retry(method=method.upper(), request_kwargs=request_kwargs)


class AsyncApiCall(t.Generic[T]):
    """Async ``ApiCall`` implementation based on httpx."""

    def __init__(  # noqa: PLR0913
        self,
        client: t.Any,
        path: str = "",
        method: str = "GET",
        timeout: float | None = None,
        headers: t.Mapping[str, str] | None = None,
        auth: Auth | None = None,
        preprocessors: Middlewares | None = None,
        postprocessors: Middlewares | None = None,
        **additional_call_params: t.Any,
    ) -> None:
        self._client = client
        self._path = path
        self._params = utils.strip_none(
            method=method,
            timeout=timeout,
            auth=auth,
            headers=headers,
        )
        self._additional_call_params = utils.strip_none(**additional_call_params)
        self._handlers = self._compose_call_pipeline(
            preprocessors=preprocessors,
            postprocessors=postprocessors,
        )

    def __repr__(self) -> str:
        handlers = [getattr(handler, "__name__", "UNKNOWN NAME") for handler in self._handlers]
        return f'ApiCall(client={self._client}, path="{self._path}", params={self._params}, pipeline={handlers})'

    def _compose_call_pipeline(
        self,
        preprocessors: Middlewares | None = None,
        postprocessors: Middlewares | None = None,
    ) -> Pipeline:
        """Compose the middleware-only pipeline used by ``AsyncApiCall``."""

        handlers: Pipeline = []
        if preprocessors:
            handlers.extend(preprocessors)
        if postprocessors:
            handlers.extend(postprocessors)
        return handlers

    def _compose_request_path(self, parameters: ApiRequestParams) -> str:
        path_params = parameters.get("path_params")
        return self._path.format(**path_params) if path_params else self._path

    def _compose_request_parameters(self, parameters: ApiRequestParams) -> ApiRequestParams:
        request_parameters = {
            key: value for key, value in parameters.items() if key != "path_params"
        }
        headers = utils.merge_headers(
            self._params.get("headers"),
            request_parameters.get("headers"),
        )
        if headers:
            request_parameters["headers"] = headers

        return {
            **self._params,
            **request_parameters,
        }

    async def _call(self, parameters: ApiRequestParams) -> httpx.Response:
        """Perform the external API request at the end of the pipeline."""

        request_path = self._compose_request_path(parameters)
        request_params = self._compose_request_parameters(parameters)
        return t.cast(httpx.Response, await self._client.call(path=request_path, **request_params))

    async def __call__(  # noqa: PLR0913
        self,
        json: JsonData | None = None,
        content: httpx._types.RequestContent | None = None,
        data: httpx._types.RequestData | None = None,
        params: QueryParams | None = None,
        path_params: PathParams | None = None,
        headers: t.Mapping[str, str] | None = None,
        files: httpx._types.RequestFiles | None = None,
    ) -> T:
        """Call the configured API method through its middleware pipeline."""

        if data is not None and json is not None:
            raise ValueError("Can't call with provided both of data= and json=")

        call_params = {
            **self._additional_call_params,
            **utils.strip_none(
                data=data,
                json=json,
                content=content,
                params=params,
                path_params=path_params,
                headers=headers,
                files=files,
            ),
        }

        handlers: t.Callable[[ApiRequestParams], t.Awaitable[t.Any]] = self._call
        for middleware in reversed(self._handlers):
            handlers = t.cast(
                t.Callable[[ApiRequestParams], t.Awaitable[t.Any]],
                handler_factory(handlers, middleware),
            )
        return t.cast(T, await handlers(call_params))

    async def __aenter__(self) -> "AsyncApiCall[T]":
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        return None


class ApiClient:
    """Own shared HTTP settings and lifecycle for configured API calls."""

    def __init__(  # noqa: PLR0913
        self,
        client_name: str,
        base_url: str,
        *,
        login: str | None = None,
        password: str | None = None,
        auth: Auth | None = None,
        headers: t.Mapping[str, str] | None = None,
        verify_ssl: VerifyTypes = True,
        timeout: float = 60,
        cert: Cert | None = None,
        retry_policy: RetryPolicy | None = None,
        preprocessors: Middlewares | None = None,
        postprocessors: Middlewares | None = None,
        **session_params: t.Any,
    ) -> None:
        if not client_name.strip():
            raise ValueError("client_name must not be empty")

        self.client_name = client_name
        self._base_url = base_url
        self._login = login
        self._password = password
        self._auth = auth
        self._headers = httpx.Headers(headers) if headers is not None else None
        self._verify_ssl = verify_ssl
        self._timeout = timeout
        self._cert = cert
        self._retry_policy = retry_policy
        self._preprocessors = tuple(preprocessors or ())
        self._postprocessors = tuple(postprocessors or ())
        self._session_params = session_params
        self._http_client: AsyncHttpClient | None = None
        self._lock: asyncio.Lock | None = None
        self._closed = False

    @property
    def is_closed(self) -> bool:
        """Whether this client has been explicitly closed."""

        return self._closed

    def __repr__(self) -> str:
        return f'ApiClient(name="{self.client_name}", base_url="{self._base_url}", closed={self._closed})'

    def _get_lock(self) -> asyncio.Lock:
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    async def _get_http_client(self) -> AsyncHttpClient:
        if self._closed:
            raise RuntimeError(f"ApiClient {self.client_name!r} is closed")

        if self._http_client is None:
            async with self._get_lock():
                if self._closed:
                    raise RuntimeError(f"ApiClient {self.client_name!r} is closed")
                if self._http_client is None:
                    self._http_client = AsyncHttpClient(
                        self._base_url,
                        login=self._login,
                        password=self._password,
                        auth=self._auth,
                        headers=self._headers,
                        verify_ssl=self._verify_ssl,
                        timeout=self._timeout,
                        cert=self._cert,
                        **self._session_params,
                    )
        return self._http_client

    def api_call(  # noqa: PLR0913
        self,
        path: str = "",
        method: str = "GET",
        *,
        timeout: float | None = None,
        headers: t.Mapping[str, str] | None = None,
        auth: Auth | None = None,
        preprocessors: Middlewares | None = None,
        postprocessors: Middlewares | None = None,
        **additional_call_params: t.Any,
    ) -> AsyncApiCall[t.Any]:
        """Create a configured call without creating an HTTP session."""

        if self._closed:
            raise RuntimeError(f"ApiClient {self.client_name!r} is closed")

        return AsyncApiCall(
            self,
            path=path,
            method=method,
            timeout=timeout,
            headers=headers,
            auth=auth,
            preprocessors=(*self._preprocessors, *(preprocessors or ())),
            postprocessors=(*self._postprocessors, *(postprocessors or ())),
            **additional_call_params,
        )

    async def call(  # noqa: PLR0913
        self,
        path: str = "",
        method: str = "GET",
        data: httpx._types.RequestData | None = None,
        json: t.Any = None,
        content: httpx._types.RequestContent | None = None,
        params: QueryParams | None = None,
        headers: t.Mapping[str, str] | None = None,
        auth: t.Any = httpx.USE_CLIENT_DEFAULT,
        files: httpx._types.RequestFiles | None = None,
        timeout: float | None = None,
    ) -> httpx.Response:
        """Execute a request using the shared client and retry policy."""

        http_client = await self._get_http_client()
        request_kwargs = {
            "path": path,
            "method": method.upper(),
            "data": data,
            "json": json,
            "content": content,
            "params": params,
            "headers": headers,
            "auth": auth,
            "files": files,
            "timeout": timeout,
        }

        policy = self._retry_policy
        if policy is None:
            return await http_client.call(**request_kwargs)

        started_at = time.monotonic()
        for attempt in range(1, policy.max_attempts + 1):
            try:
                response = await http_client.call(**request_kwargs)
            except policy.retry_exceptions:
                if method.upper() not in policy.retry_methods or attempt == policy.max_attempts:
                    raise
                delay = policy.delay(attempt)
                await AsyncHttpClient._sleep_before_retry(policy, started_at, delay)
                continue

            should_retry = method.upper() in policy.retry_methods and response.status_code in policy.retry_status_codes
            if not should_retry or attempt == policy.max_attempts:
                return response

            delay = max(policy.delay(attempt), policy.retry_after(response))
            await response.aclose()
            await AsyncHttpClient._sleep_before_retry(policy, started_at, delay)

        raise AssertionError("retry loop exited without returning or raising")

    async def __aenter__(self) -> "ApiClient":
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.close()

    async def close(self) -> None:
        """Close the shared session; safe to call multiple times."""

        async with self._get_lock():
            if self._closed:
                return
            self._closed = True
            http_client = self._http_client
            self._http_client = None
            if http_client is not None:
                await http_client.close()
