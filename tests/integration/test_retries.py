"""
Публичные вызовы, ответы HTTPX, повторы и отмена.
"""

import asyncio
import math

from collections import Counter
from collections.abc import AsyncIterator, Callable
from unittest.mock import Mock

import httpx
import pytest

from tenacity import (
    AsyncRetrying,
    RetryCallState,
    TryAgain,
    retry_always,
    stop_after_attempt,
    wait_fixed,
)

from api_call import ApiClient, RetryPolicy


pytestmark = pytest.mark.anyio
BASE = "https://orders.test"
TWO = RetryPolicy(max_attempts=2)
PUT = RetryPolicy(
    max_attempts=2,
    retry_methods=frozenset({"PUT", "DELETE"}),
)


def template(limit: int = 2) -> AsyncRetrying:
    """
    Запрашивает повтор любого исхода, в том числе успешного.
    """

    return AsyncRetrying(
        stop=stop_after_attempt(max_attempt_number=limit),
        retry=retry_always,
        reraise=True,
    )


class Service:
    """
    Сохраняет отправленные запросы, возвращает заданные ответы или ошибки.
    """

    def __init__(
        self,
        *outcomes: int | httpx.Response | BaseException,
    ) -> None:
        """
        Последний исход сохраняется до конца теста.
        """

        self.outcomes = outcomes or (503,)
        self.requests: list[httpx.Request] = []

    def __call__(
        self,
        request: httpx.Request,
    ) -> httpx.Response:
        """
        Воспроизводит один сбой или ответ после чтения запроса.
        """

        index = min(len(self.requests), len(self.outcomes) - 1)
        self.requests.append(request)
        outcome = self.outcomes[index]
        if isinstance(outcome, BaseException):
            raise outcome
        if isinstance(outcome, httpx.Response):
            return outcome

        return httpx.Response(
            status_code=outcome,
            text="busy",
        )

    def client(
        self,
        retry: RetryPolicy | AsyncRetrying | None = None,
    ) -> ApiClient:
        """
        Подменяет только внешний сервис.
        """

        return ApiClient(
            base_url=BASE,
            retry=retry,
            transport=httpx.MockTransport(handler=self),
        )


async def test_no_nested_retry_loop() -> None:
    """
    Две настройки отклоняются до отправки и не дают шести попыток.
    """

    service = Service()
    constructor: Callable[..., ApiClient] = ApiClient
    with pytest.raises(expected_exception=TypeError):
        constructor(
            base_url=BASE,
            retry=TWO,
            transport=httpx.MockTransport(handler=service),
            retry_config={"total": 3},
        )

    assert service.requests == []


@pytest.mark.parametrize(
    argnames="policy",
    argvalues=[
        None,
        RetryPolicy(),
        RetryPolicy(
            max_attempts=2,
            max_elapsed=0,
        ),
        AsyncRetrying(enabled=False),
        template(limit=1),
    ],
)
async def test_single_attempt_bypasses_tenacity(
    monkeypatch: pytest.MonkeyPatch,
    policy: RetryPolicy | AsyncRetrying | None,
) -> None:
    """
    Даже при нулевом бюджете первый ответ доступен без входа в Tenacity.
    """

    monkeypatch.setattr(
        target=AsyncRetrying,
        name="__call__",
        value=Mock(side_effect=AssertionError),
    )
    service = Service()
    async with service.client(retry=policy) as client:
        response = await client.get()()

    assert len(service.requests) == 1
    assert response.status_code == 503
    assert response.text == "busy"


@pytest.mark.parametrize(
    argnames="policy",
    argvalues=[TWO, template()],
)
@pytest.mark.parametrize(
    argnames="status",
    argvalues=[408, 429, 500, 502, 503, 504],
)
async def test_temporary_status(
    policy: RetryPolicy | AsyncRetrying,
    status: int,
) -> None:
    """
    Временный отказ допускает вторую попытку.
    """

    service = Service(status, 200)
    async with service.client(retry=policy) as client:
        response = await client.get()()

    assert len(service.requests) == 2
    assert response.status_code == 200


@pytest.mark.parametrize(
    argnames="error",
    argvalues=[
        httpx.ConnectError(message="network"),
        httpx.ConnectTimeout(message="connect"),
        httpx.ReadError(message="connection"),
        httpx.ReadTimeout(message="read"),
    ],
)
async def test_transport_error_then_status_share_limit(
    error: httpx.TransportError,
) -> None:
    """
    Отказы сети и HTTP используют общий лимит, последний ответ читается.
    """

    service = Service(error, 503, 200)
    async with service.client(retry=TWO) as client:
        response = await client.options()()

    assert len(service.requests) == 2
    assert response.status_code == 503
    assert response.text == "busy"


@pytest.mark.parametrize(
    argnames="policy",
    argvalues=[TWO, template()],
)
async def test_last_exception_preserved(
    policy: RetryPolicy | AsyncRetrying,
) -> None:
    """
    Исчерпание попыток оставляет вызывающему исходную последнюю ошибку.
    """

    error = httpx.ReadTimeout(message="last")
    service = Service(503, error, 200)
    async with service.client(retry=policy) as client:
        with pytest.raises(expected_exception=httpx.ReadTimeout) as raised:
            await client.head()()

    assert len(service.requests) == 2
    assert raised.value is error


async def test_native_default_predicate_only_retries_exceptions() -> None:
    """
    Нативная стратегия по умолчанию останавливается на HTTP-ответе.
    """

    policy = AsyncRetrying(stop=stop_after_attempt(max_attempt_number=3))
    service = Service(httpx.ConnectTimeout(message="connect"), 503, 200)
    async with service.client(retry=policy) as client:
        response = await client.get()()

    assert len(service.requests) == 2
    assert response.status_code == 503


@pytest.mark.parametrize(
    argnames="outcome",
    argvalues=[
        200,
        404,
        425,
        httpx.WriteTimeout(message="write"),
        httpx.RemoteProtocolError(message="x"),
    ],
)
async def test_no_native_callbacks_for_other_outcomes(
    outcome: int | httpx.TransportError,
) -> None:
    """
    Пользовательская стратегия видит только разрешённые временные отказы.
    """

    policy = template()
    policy.retry = Mock(side_effect=AssertionError)
    service = Service(outcome)
    async with service.client(retry=policy) as client:
        if isinstance(outcome, int):
            response = await client.get()()
            assert response.status_code == outcome
        else:
            with pytest.raises(expected_exception=type(outcome)) as raised:
                await client.get()()
            assert raised.value is outcome

    assert len(service.requests) == 1


@pytest.mark.parametrize(
    argnames="policy",
    argvalues=[TWO, template()],
)
async def test_writes_are_sent_once(
    monkeypatch: pytest.MonkeyPatch,
    policy: RetryPolicy | AsyncRetrying,
) -> None:
    """
    Даже при отказе чтения POST, GraphQL, PATCH и неявный PUT однократны.
    """

    monkeypatch.setattr(
        target=AsyncRetrying,
        name="__call__",
        value=Mock(side_effect=AssertionError),
    )
    service = Service(httpx.ReadTimeout(message="read"))
    async with service.client(retry=policy) as client:
        mutation = client.graphql(document="mutation { create }")
        query = client.graphql(document="query { list }")
        for pending in (
            client.post()(),
            client.patch()(),
            client.put()(),
            client.delete()(),
            mutation().retry(policy),
            query().retry(policy),
        ):
            with pytest.raises(expected_exception=httpx.ReadTimeout):
                await pending

    assert len(service.requests) == 6


async def test_explicit_put_and_delete_replay_bytes() -> None:
    """
    Все попытки используют разные запросы с идентичным телом.
    """

    service = Service()
    async with service.client(retry=PUT) as client:
        await client.put().body(value=1)
        await client.delete().content(b"value")

    first, second, third, fourth = service.requests
    assert first is not second
    assert first.content == second.content == b'{"value":1}'
    assert third is not fourth
    assert third.content == fourth.content == b"value"


async def test_put_stream_is_not_replayed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Даже разрешённый PUT отправляет поток или файлы только один раз.
    """

    async def stream() -> AsyncIterator[bytes]:
        """
        Единожды выдаёт данные.
        """

        yield b"payload"

    monkeypatch.setattr(
        target=AsyncRetrying,
        name="__call__",
        value=Mock(side_effect=AssertionError),
    )
    service = Service(503, httpx.ReadTimeout(message="read"))
    async with service.client(retry=PUT) as client:
        upload = client.put()
        response = await upload.content(stream())
        with pytest.raises(expected_exception=httpx.ReadTimeout):
            await upload.files(file=("a.txt", b"part"))

    first, second = service.requests
    assert first.content == b"payload"
    assert b"part" in second.content
    assert response.status_code == 503


class ExplicitRetry(TryAgain):
    """
    Проверяет обработку подклассов сигнала Tenacity.
    """


@pytest.mark.parametrize(
    argnames="policy",
    argvalues=[TWO, template()],
)
async def test_try_again_is_never_replayed(
    monkeypatch: pytest.MonkeyPatch,
    policy: RetryPolicy | AsyncRetrying,
) -> None:
    """
    F-006. Сигнал из потока POST или транспорта GET проходит без повтора.
    """

    signal = ExplicitRetry()
    attempts: list[str] = []
    chunks: list[bytes] = []

    async def stream() -> AsyncIterator[bytes]:
        """
        После первой части потока запрашивает принудительный повтор.
        """

        yield b"payload"
        raise signal

    class Transport(httpx.AsyncBaseTransport):
        """
        В отличие от MockTransport, учитывает сбой при чтении тела запроса.
        """

        async def handle_async_request(
            self,
            request: httpx.Request,
        ) -> httpx.Response:
            """
            Читает поток и инициирует сбой для GET.
            """

            attempts.append(request.method)
            assert isinstance(request.stream, httpx.AsyncByteStream)
            async for chunk in request.stream:
                if chunk:
                    chunks.append(chunk)

            raise signal

    def process(response: httpx.Response) -> httpx.Response:
        """
        Отклоняет неожиданный вызов постпроцессора.
        """

        raise AssertionError(response.status_code)

    if isinstance(policy, AsyncRetrying):
        policy.wait = Mock(side_effect=AssertionError)
        policy.stop = Mock(side_effect=AssertionError)
    monkeypatch.setattr(
        target="api_call._retry.sleep",
        name=Mock(side_effect=AssertionError),
    )
    async with ApiClient(
        base_url=BASE,
        retry=policy,
        transport=Transport(),
    ) as client:
        with pytest.raises(expected_exception=TryAgain) as post_error:
            await client.post(postprocessors=(process,)).content(stream())
        with pytest.raises(expected_exception=TryAgain) as get_error:
            await client.get(postprocessors=(process,))()

    assert post_error.value is get_error.value is signal
    assert attempts == ["POST", "GET"]
    assert chunks == [b"payload"]


@pytest.mark.parametrize(
    argnames="custom",
    argvalues=[RetryPolicy(max_attempts=3), template(limit=3)],
)
async def test_branch_precedence_and_independent_attempts(
    custom: RetryPolicy | AsyncRetrying,
) -> None:
    """
    Три ветви и последующий вызов наследуют только ближайшее правило.
    """

    calls: Counter[str] = Counter()

    async def busy(request: httpx.Request) -> httpx.Response:
        """
        Уступает управление во время попытки, фиксируя заголовок ветви.
        """

        calls[request.headers["branch"]] += 1
        await asyncio.sleep(delay=0)
        return httpx.Response(status_code=503)

    async with ApiClient(
        base_url=BASE,
        retry=template(limit=4),
        transport=httpx.MockTransport(handler=busy),
    ) as client:
        operation = client.get(retry=TWO)
        pending = operation()
        with pytest.raises(expected_exception=ValueError):
            _ = pending.retry(None).retry(custom)
        assert not calls

        await asyncio.gather(
            pending.headers(branch="inherit"),
            pending.headers(branch="off").retry(None),
            pending.retry(custom).headers(branch="custom"),
        )
        await operation().headers(branch="later")
        await client.get(retry=None)().headers(branch="disabled")
        await client.get()().headers(branch="client")

    assert calls == {
        "inherit": 2,
        "off": 1,
        "custom": 3,
        "later": 2,
        "disabled": 1,
        "client": 4,
    }


async def test_concurrent_native_copies() -> None:
    """
    Параллельные операции не меняют счётчики или настройки владельца.
    """

    calls: Counter[str] = Counter()
    policy = template(limit=3)

    async def recover(request: httpx.Request) -> httpx.Response:
        """
        Первая операция восстанавливается на второй отправке.
        """

        path = request.url.path
        calls[path] += 1
        await asyncio.sleep(delay=0)
        if path == "/a" and calls[path] == 2:
            return httpx.Response(status_code=200)

        return httpx.Response(status_code=503)

    async with ApiClient(
        base_url=BASE,
        retry=policy,
        transport=httpx.MockTransport(handler=recover),
    ) as client:
        first = client.get(path="/a")
        second = client.get(
            path="/b",
            retry=policy,
        )
        third = client.get(path="/c").retry(policy)
        policy.stop = stop_after_attempt(max_attempt_number=1)
        a, b, c = await asyncio.gather(first(), second(), third)

    assert (a.status_code, b.status_code, c.status_code) == (200, 503, 503)
    assert calls == {"/a": 2, "/b": 3, "/c": 3}
    assert not policy.statistics


class Clock:
    """
    Управляет временем процесса и сна независимо от системного времени.
    """

    def __init__(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """
        Подменяет только часы и ожидание модуля повторов.
        """

        self.elapsed = 0.0
        self.extra = 0.0
        self.delays: list[float] = []
        monkeypatch.setattr(
            target="api_call._retry.monotonic",
            name=lambda: self.elapsed,
        )
        monkeypatch.setattr(
            target="api_call._retry.time",
            name=lambda: 0.0,
        )
        monkeypatch.setattr(
            target="api_call._retry.sleep",
            name=self.sleep,
        )

    async def sleep(
        self,
        delay: float,
    ) -> None:
        """
        Имитирует задержку планировщика сверх запрошенного сна.
        """

        self.elapsed += delay + self.extra
        self.delays.append(delay)


@pytest.mark.parametrize(
    argnames=("header", "delays"),
    argvalues=[
        ("5", [5]),
        ("Thu, 01 Jan 1970 00:00:06 GMT", [6]),
        ("Wed, 31 Dec 1969 23:59:59 GMT", [2]),
        ("invalid", [2]),
        ("3.5", [2]),
        ("inf", [2]),
        ("9" * 5000, []),
        ("11", []),
    ],
)
async def test_retry_after(
    monkeypatch: pytest.MonkeyPatch,
    header: str,
    delays: list[float],
) -> None:
    """
    Секунды и HTTP-дата задают минимальную паузу в пределах max_backoff.
    """

    clock = Clock(monkeypatch=monkeypatch)
    first = httpx.Response(
        status_code=429,
        headers={"Retry-After": header},
        text="busy",
    )
    service = Service(first, 200)
    policy = RetryPolicy(
        max_attempts=2,
        max_backoff=10,
        backoff_factor=2,
    )
    async with service.client(retry=policy) as client:
        result = await client.get()()

    assert first.is_closed
    assert clock.delays == delays
    assert len(service.requests) == 1 + len(delays)
    if delays:
        assert result.status_code == 200
    else:
        assert result is first
        assert result.text == "busy"


async def test_exponential_backoff_then_cap(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Пауза с разбросом растёт до заданной границы.
    """

    clock = Clock(monkeypatch=monkeypatch)
    monkeypatch.setattr(
        target="api_call._retry.uniform",
        name=Mock(return_value=0.25),
    )
    policy = RetryPolicy(
        max_attempts=4,
        max_backoff=3,
        backoff_factor=1,
        jitter=0.5,
    )
    service = Service()
    async with service.client(retry=policy) as client:
        await client.get()()

    assert len(service.requests) == 4
    assert clock.delays == [1.25, 2.25, 3]


@pytest.mark.parametrize(
    argnames="budget",
    argvalues=[0.02, 5],
)
async def test_retry_after_exceeding_budget(
    monkeypatch: pytest.MonkeyPatch,
    budget: float,
) -> None:
    """
    Не сокращает пятисекундную паузу до остатка бюджета.
    """

    clock = Clock(monkeypatch=monkeypatch)
    first = httpx.Response(
        status_code=503,
        headers={"Retry-After": "5"},
        text="busy",
    )
    service = Service(first, 200)
    policy = RetryPolicy(
        max_attempts=2,
        max_elapsed=budget,
    )
    async with service.client(retry=policy) as client:
        response = await client.get()()

    assert len(service.requests) == 1
    assert response is first
    assert response.text == "busy"
    assert clock.delays == []


@pytest.mark.parametrize(
    argnames="native",
    argvalues=[True, False],
)
async def test_expired_after_sleep(
    monkeypatch: pytest.MonkeyPatch,
    native: bool,
) -> None:
    """
    Просроченный сон оставляет последний ответ или исходную ошибку.
    """

    clock = Clock(monkeypatch=monkeypatch)
    clock.extra = 59
    policy: RetryPolicy | AsyncRetrying
    if native:
        policy = template()
        policy.wait = wait_fixed(wait=1)
    else:
        policy = RetryPolicy(
            max_attempts=2,
            max_elapsed=60,
            backoff_factor=1,
        )

    error = httpx.ReadTimeout(message="read")
    service = Service(503, error, 200)
    async with service.client(retry=policy) as client:
        response = await client.get()()
        with pytest.raises(expected_exception=httpx.ReadTimeout) as raised:
            await client.get()()

    assert response.status_code == 503
    assert len(service.requests) == 2
    assert raised.value is error
    assert clock.delays == [1, 1]


async def test_native_absolute_limits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Даже без остановки стратегии допускаются максимум 10 отправок и 60 с.
    """

    clock = Clock(monkeypatch=monkeypatch)
    service = Service()
    policy = template()
    policy.stop = Mock(return_value=False)
    async with service.client(retry=policy) as client:
        response = await client.get()()
        assert response.status_code == 503
        assert len(service.requests) == 10
        policy.wait = wait_fixed(wait=60)
        await client.get().retry(policy)

    assert len(service.requests) == 11
    assert clock.elapsed == 0


async def test_async_strategies_observe_effective_delay(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Ожидает результат всех стратегий, передаёт stop значение Retry-After.
    """

    clock = Clock(monkeypatch=monkeypatch)
    events: list[str] = []

    async def retry(state: RetryCallState) -> bool:
        """
        Разрешает первую повторную попытку.
        """

        events.append("retry")
        return state.attempt_number == 1

    async def wait(state: RetryCallState) -> float:
        """
        Возвращает задержку короче указанной сервером.
        """

        events.append("wait")
        return float(state.attempt_number)

    async def stop(state: RetryCallState) -> bool:
        """
        Прекращает попытки из-за длинной паузы.
        """

        events.append("stop")
        return state.upcoming_sleep == 5

    policy = template()
    policy.retry = Mock(side_effect=retry)
    policy.wait = Mock(side_effect=wait)
    policy.stop = Mock(side_effect=stop)
    service = Service(
        httpx.Response(
            status_code=503,
            headers={"Retry-After": "5"},
        ),
        200,
    )
    async with service.client(retry=policy) as client:
        result = await client.get()()

    assert result.status_code == 503
    assert events == ["retry", "wait", "stop"]
    assert not clock.delays
    assert len(service.requests) == 1


@pytest.mark.parametrize(
    argnames=("strategy", "value"),
    argvalues=[
        ("retry", 1),
        ("stop", 0),
        ("wait", -1),
        ("wait", True),
        ("wait", math.inf),
        ("wait", math.nan),
    ],
)
async def test_strategy_bad_result(
    strategy: str,
    value: int | float,
) -> None:
    """
    Проверяет результат каждой стратегии до дополнительной отправки.
    """

    policy = template()
    setattr(policy, strategy, Mock(return_value=value))
    service = Service()
    async with service.client(retry=policy) as client:
        with pytest.raises(expected_exception=ValueError):
            await client.get()()

    assert len(service.requests) == 1


@pytest.mark.parametrize(
    argnames="stage",
    argvalues=["send", "wait"],
)
@pytest.mark.parametrize(
    argnames="policy",
    argvalues=[TWO, template()],
)
async def test_cancellation(
    monkeypatch: pytest.MonkeyPatch,
    stage: str,
    policy: RetryPolicy | AsyncRetrying,
) -> None:
    """
    Отмена во время отправки или сна прерывает вызов без повтора.
    """

    entered = asyncio.Event()
    methods: list[str] = []

    async def pause() -> None:
        """
        Обозначает место отмены и ждёт её.
        """

        entered.set()
        await asyncio.Event().wait()

    async def send(request: httpx.Request) -> httpx.Response:
        """
        Задерживает ответ либо возвращает временный отказ.
        """

        methods.append(request.method)
        if stage == "send":
            await pause()

        return httpx.Response(status_code=503)

    async def sleep(delay: float) -> None:
        """
        Останавливается в точке ожидания до повтора.
        """

        assert delay == 0
        await pause()

    monkeypatch.setattr(
        target="api_call._retry.sleep",
        name=sleep,
    )
    async with ApiClient(
        base_url=BASE,
        retry=policy,
        transport=httpx.MockTransport(handler=send),
    ) as client:
        task = asyncio.create_task(coro=client.get()().run())
        await asyncio.wait_for(
            fut=entered.wait(),
            timeout=2,
        )
        task.cancel()
        with pytest.raises(expected_exception=asyncio.CancelledError):
            await task

    assert methods == ["GET"]
