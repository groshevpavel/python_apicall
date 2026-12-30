import httpx
import pytest

from api_call import ApiClient, RequestSpec, RetryPolicy
from api_call.processors import after


pytestmark = pytest.mark.anyio
URL = "https://example.test"


async def test_auth_headers_timeout_precedence() -> None:
    """
    Проверяет три уровня настроек и отсутствие повторов заголовка.
    """

    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        """
        Сохраняет готовый запрос.
        """

        seen.append(request)
        return httpx.Response(status_code=200)

    headers = {"Accept": "op"}
    timeout = httpx.Timeout(timeout=2)
    async with ApiClient(
        base_url=URL,
        headers={"Accept": "client"},
        auth=("user", "secret"),
        transport=httpx.MockTransport(handler=record),
    ) as client:
        get = client.get(
            headers=headers,
            timeout=timeout,
        )
        headers["Accept"] = "changed"
        timeout.read = 7
        await get()
        await get().headers(accept="call").auth(None).timeout(3)
        await client.get()()
        await client.get(auth=None).auth(("a", "b"))

    first, second, third, fourth = seen
    assert first.headers["Authorization"] == "Basic dXNlcjpzZWNyZXQ="
    assert first.headers.get_list(key="accept") == ["op"]
    assert first.extensions["timeout"]["read"] == 2
    assert "authorization" not in second.headers
    assert second.headers.get_list(key="accept") == ["call"]
    assert second.extensions["timeout"]["read"] == 3
    assert third.headers.get_list(key="accept") == ["client"]
    assert third.extensions["timeout"]["read"] == 60
    assert fourth.headers["Authorization"] == "Basic YTpi"


async def test_async_processors_run_in_declared_order() -> None:
    """
    Подготовка и разбор выполняются по одному разу за две попытки GET.
    """

    events: list[str] = []

    class Prepare:
        """
        Возвращает локальный запрос после асинхронного шага.
        """

        def __init__(
            self,
            name: str,
            /,
        ) -> None:
            """
            Запоминает только метку шага.
            """

            self.name = name

        async def __call__(
            self,
            request: RequestSpec,
            /,
        ) -> RequestSpec:
            """
            Фиксирует порядок вызова.
            """

            events.append(self.name)
            return request

    def respond(request: httpx.Request) -> httpx.Response:
        """
        Сначала отказывает, затем возвращает данные.
        """

        assert request.method == "GET"
        code = 200 if "503" in events else 503
        events.append(str(object=code))
        return httpx.Response(
            status_code=code,
            json={"id": 42},
        )

    async def decode(response: httpx.Response) -> object:
        """
        Декодирует итоговый ответ асинхронным процессором.
        """

        events.append("decode")
        return after.json(response)

    def convert(data: object) -> int:
        """
        Проверяет тип входа после асинхронного шага.
        """

        events.append("convert")
        assert data == {"id": 42}
        return 42

    async with ApiClient(
        base_url=URL,
        preprocessors=(Prepare("client"),),
        retry=RetryPolicy(max_attempts=2),
        transport=httpx.MockTransport(handler=respond),
    ) as client:
        get = (
            client.get(
                preprocessors=(Prepare("factory"),),
                postprocessors=(after.raise_for_status,),
            )
            .preprocessors(Prepare("operation"))
            .postprocessors(decode)
        )
        pending = get().preprocessors(Prepare("call")).postprocessors(convert)
        assert events == []
        assert await pending == 42
        assert events == [
            "client",
            "factory",
            "operation",
            "call",
            "503",
            "200",
            "decode",
            "convert",
        ]
        events.clear()
        assert await get() == {"id": 42}
        assert "call" not in events
        assert "convert" not in events
