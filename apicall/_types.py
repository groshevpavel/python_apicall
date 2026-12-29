import ssl
import typing as t


T = t.TypeVar("T")

ApiResponseAny = t.Any
ApiResponseDict = t.MutableMapping[str, t.Any]
ApiRequestParams = dict[str, t.Any]
Auth = tuple[str, str]
ProcessorHandler = t.Callable[[ApiRequestParams], t.Awaitable[t.Any] | t.Any]
Cert = str | tuple[str, str | None] | tuple[str, str | None, str | None] | None
Files = t.Sequence[t.IO[str] | str]
Headers = t.MutableMapping[str, str | int]
JsonData = dict[str, object] | list[dict[str, object]]
Middleware = t.Callable[[ApiRequestParams, t.Callable[..., t.Any]], t.Any]
Middlewares = t.Sequence[Middleware]
PathParams = t.MutableMapping[str, str | int]
Pipeline = list[Middleware]
QueryParams = t.MutableMapping[str, str | int | list[str | int]]
RetryConfig = dict[str, str | int]
RequestData = t.Mapping[str, t.Any]
RequestContent = str | bytes | t.Iterable[bytes] | t.AsyncIterable[bytes]
VerifyTypes = str | bool | ssl.SSLContext


