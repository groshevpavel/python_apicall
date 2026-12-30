import asyncio
import json

from collections.abc import AsyncIterator, Callable
from io import BytesIO

import httpx
import pytest

from api_call import ApiClient


pytestmark = pytest.mark.anyio


async def test_nested_input_copied_at_call() -> None:
    """
    По F-009 два отложенных вызова видят свои значения вложенного поля.
    """

    seen: list[int] = []

    def respond(request: httpx.Request) -> httpx.Response:
        """
        Записывает номер версии именно из тела запроса.
        """

        seen.append(json.loads(s=request.content)["meta"]["version"])
        return httpx.Response(status_code=200)

    async with ApiClient(
        client_name="orders",
        base_url="https://orders.test",
        transport=httpx.MockTransport(handler=respond),
    ) as client:
        save = client.post()
        payload = {"meta": {"version": 1}}
        first = save(**payload)
        payload["meta"]["version"] = 2
        second = save(**payload)
        assert not seen
        await asyncio.gather(first, second)
        assert seen == [1, 2]


async def test_no_handler_continuation() -> None:
    """
    Регистрация старого продолжения отклоняется до отправки.
    """

    def legacy(
        request: object,
        handler: object,
    ) -> object:
        """
        Представляет обработчик старой формы.
        """

        return request, handler

    async with ApiClient(
        client_name="orders",
        base_url="https://orders.test",
    ) as client:
        factory: Callable[..., object] = client.get
        with pytest.raises(expected_exception=TypeError):
            factory(preprocessors=(legacy,))
        with pytest.raises(expected_exception=TypeError):
            client.get(postprocessors=(legacy,))


async def test_data_channels_are_call_arguments_only() -> None:
    """
    Новые REST-фабрики по контракту 1.2 не принимают данные запроса.
    """

    async with ApiClient(base_url="https://orders.test") as client:
        factory: Callable[..., object] = client.post
        for option in ("params", "json", "data", "files", "content", "build"):
            with pytest.raises(expected_exception=TypeError):
                factory(**{option: {}})


async def test_branches_and_shortcuts() -> None:
    """
    Краткая и явная формы дают независимые запросы в любом порядке.
    """

    def echo(request: httpx.Request) -> httpx.Response:
        """
        Передаёт клиенту полученные данные.
        """

        return httpx.Response(
            status_code=200,
            json=[
                request.url.path,
                request.url.query.decode(),
                request.headers["x-region"],
                json.loads(s=request.content),
            ],
        )

    async with ApiClient(
        base_url="https://orders.test/api",
        transport=httpx.MockTransport(handler=echo),
    ) as client:
        save = client.post(path="/{id}")
        base = save.params(validate=True)
        left = base.path(id=1).headers({"X-Region": "a"}).body(id=11)
        right = base.body(id=22).headers({"X-Region": "b"}).path(id=2)
        first, second = await asyncio.gather(left, right)
        assert first.json() == ["/api/1", "validate=true", "a", {"id": 11}]
        assert second.json() == ["/api/2", "validate=true", "b", {"id": 22}]

        payload: dict[str, object] = {
            "headers": 0,
            "timeout": None,
            "self": True,
            "retry": "custom",
            "params": [],
            "body": {"json": {}},
            "files": False,
            "preprocessors": False,
            "postprocessors": False,
        }
        request = save(id=3, **payload).params(dry=True)
        response = await request.headers({"X-Region": "c"})
        assert response.json() == ["/api/3", "dry=true", "c", payload]


async def test_pending_used_once_even_on_cancellation() -> None:
    """
    Два старта одного объекта не могут дублировать POST даже при отмене.
    """

    started = asyncio.Event()
    calls = 0

    async def block(request: httpx.Request) -> httpx.Response:
        """
        Останавливает первую отправку, следующие завершаются сразу.
        """

        nonlocal calls
        calls += 1
        if calls == 1:
            started.set()
            await asyncio.Event().wait()
        return httpx.Response(
            status_code=200,
            request=request,
        )

    async with ApiClient(
        base_url="https://orders.test",
        transport=httpx.MockTransport(handler=block),
    ) as client:
        save = client.post()
        pending = save(id=1)
        task = asyncio.create_task(coro=pending.run())
        await asyncio.wait_for(
            fut=started.wait(),
            timeout=2,
        )
        with pytest.raises(expected_exception=RuntimeError):
            await pending
        task.cancel()
        with pytest.raises(expected_exception=asyncio.CancelledError):
            await task
        with pytest.raises(expected_exception=RuntimeError):
            await pending.run()
        with pytest.raises(expected_exception=RuntimeError):
            _ = pending.timeout(2)
        assert calls == 1

        await asyncio.gather(save(id=1), save(id=1))
        assert calls == 3


async def test_stream_shared_between_descendants() -> None:
    """
    Соседи с общим потоком соревнуются за одну отправку.
    """

    sent: list[bytes] = []

    async def stream() -> AsyncIterator[bytes]:
        """
        Отдаёт единственный фрагмент.
        """

        yield b"body"

    def record(request: httpx.Request) -> httpx.Response:
        """
        Сохраняет переданное тело без повторного чтения файла.
        """

        sent.append(request.content)
        return httpx.Response(status_code=200)

    async with ApiClient(
        base_url="https://orders.test",
        transport=httpx.MockTransport(handler=record),
    ) as client:
        save = client.post()
        base = save.content(stream())
        await base.headers(id="first")
        with pytest.raises(expected_exception=RuntimeError):
            await base.headers(id="second")
        assert sent == [b"body"]

        file = BytesIO(initial_bytes=b"single")
        upload = save.files(file=("a.txt", file))
        await upload.form(tag="a")
        with pytest.raises(expected_exception=RuntimeError):
            await upload.form(tag="b")
        assert len(sent) == 2 and b"single" in sent[-1]
        assert not file.closed

        copyable = save.files(file=("a.txt", b"copyable"))
        await asyncio.gather(copyable.form(tag="a"), copyable.form(tag="b"))
        assert len(sent) == 4
        assert b"copyable" in sent[-2] and b"copyable" in sent[-1]


async def test_collisions_rejected_before_http() -> None:
    """
    Повтор канала и неоднозначное распределение данных дают ошибку.
    """

    def fail(request: httpx.Request) -> httpx.Response:
        """
        Запрещает HTTP при некорректной конфигурации.
        """

        pytest.fail(reason=request.method)

    async with ApiClient(
        base_url="https://orders.test",
        transport=httpx.MockTransport(handler=fail),
    ) as client:
        save = client.post(path="/{id}")
        pending = save.path(id=1)
        with pytest.raises(expected_exception=ValueError):
            await pending.path(id=2)
        with pytest.raises(expected_exception=ValueError):
            await pending.headers(Region="a").headers(region="b")
        with pytest.raises(expected_exception=ValueError):
            await pending.params(page=1).params(page=2)
        with pytest.raises(expected_exception=ValueError):
            await pending.body(None).body()
        with pytest.raises(expected_exception=ValueError):
            await pending.body({}).form(field="x")
        with pytest.raises(expected_exception=ValueError):
            await pending.body(None).content(b"")
        with pytest.raises(expected_exception=ValueError):
            await pending.content(b"").files(file=b"")
        with pytest.raises(expected_exception=ValueError):
            await pending.timeout(1).timeout(2)
        with pytest.raises(expected_exception=ValueError):
            await pending.retry(None).retry(None)
        with pytest.raises(expected_exception=ValueError):
            await pending.auth(None).auth(None)
        with pytest.raises(expected_exception=ValueError):
            await save(id=1).path(id=2)
        with pytest.raises(expected_exception=ValueError):
            await save(id=1).body(None)
        with pytest.raises(expected_exception=ValueError):
            await client.get()().params(page=1)
        with pytest.raises(expected_exception=ValueError):
            await pending.body({}, field=1)
        with pytest.raises(expected_exception=ValueError):
            await pending.params({}, page=2)
        assert not callable(pending)
