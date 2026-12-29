"""Жизненный цикл общей асинхронной сессии."""

import asyncio

from unittest.mock import patch

import httpx
import pytest

from api_call import ApiClient, RequestSpec


pytestmark = pytest.mark.anyio


async def test_lazy_session_without_context() -> None:
    """
    Отложенный старт создаёт одну сессию для параллельных операций.
    """

    transport = httpx.MockTransport(
        handler=lambda _req: httpx.Response(status_code=200)
    )
    with patch(
        target="httpx.AsyncClient",
        wraps=httpx.AsyncClient,
    ) as factory:
        client = ApiClient(
            base_url="https://orders.test",
            transport=transport,
        )
        get = client.get(path="/orders/{key}")
        requests = [
            get(key=index)
            for index in range(50)
        ]  # fmt: skip
        pending = get(key=42)
        factory.assert_not_called()
        results = await asyncio.gather(*requests)
        assert len(results) == 50
        factory.assert_called_once()
        await asyncio.gather(client.close(), client.close())

    assert client.is_closed
    with pytest.raises(expected_exception=RuntimeError):
        await pending
    with pytest.raises(expected_exception=RuntimeError):
        await get(key=3)
    with pytest.raises(expected_exception=RuntimeError):
        client.get(path="/more")


async def test_close_waits_after_waiter_is_cancelled() -> None:
    """
    Завершение переживает отмену ожидающего и ждёт уже принятый вызов.
    """

    started = asyncio.Event()
    release = asyncio.Event()
    finished = asyncio.Event()

    class Counter(httpx.MockTransport):
        """
        Подсчитывает фактические закрытия транспорта.
        """

        closes = 0

        async def aclose(self) -> None:
            """
            Отмечает завершение сетевой части клиента.
            """

            self.closes += 1
            finished.set()

    async def hold(request: RequestSpec) -> RequestSpec:
        """
        Задерживает создание сессии до начала закрытия.
        """

        started.set()
        await release.wait()
        return request

    transport = Counter(handler=lambda _req: httpx.Response(status_code=200))
    client = ApiClient(
        base_url="https://orders.test",
        transport=transport,
    )
    get = client.get(path="/orders").preprocessors(hold)
    task = asyncio.create_task(coro=get().run())
    await asyncio.wait_for(
        fut=started.wait(),
        timeout=3,
    )
    first = asyncio.create_task(coro=client.close())
    await asyncio.sleep(delay=0)
    assert not first.done()
    with pytest.raises(expected_exception=RuntimeError):
        await get()
    first.cancel()
    with pytest.raises(expected_exception=asyncio.CancelledError):
        await first
    assert not finished.is_set()
    release.set()
    assert (await task).status_code == 200
    await asyncio.wait_for(
        fut=finished.wait(),
        timeout=3,
    )
    await client.close()
    assert transport.closes == 1


@pytest.mark.parametrize(
    argnames="nested",
    argvalues=[False, True],
)
async def test_close_from_processor(nested: bool) -> None:
    """
    Отклоняет ожидание своего же вызова без взаимной блокировки.
    """

    client = ApiClient(
        base_url="https://orders.test",
        transport=httpx.MockTransport(
            handler=lambda _req: httpx.Response(status_code=200)
        ),
    )

    async def close_inside(request: RequestSpec) -> RequestSpec:
        """
        Пытается закрыть клиента до отправки своего запроса.
        """

        if nested:
            await asyncio.create_task(coro=client.close())
        else:
            await client.close()
        return request

    async with client:
        op = client.get(path="/").preprocessors(close_inside)
        with pytest.raises(expected_exception=RuntimeError):
            await asyncio.wait_for(
                fut=op(),
                timeout=3,
            )
        assert not client.is_closed
        assert (await client.get(path="/")()).status_code == 200


async def test_cancelled_transport_releases_client() -> None:
    """
    При отмене сетевой операции ожидание close успешно завершается.
    """

    started = asyncio.Event()

    async def wait_forever(_request: httpx.Request) -> httpx.Response:
        """
        Подтверждает старт и ждёт отмены.
        """

        started.set()
        await asyncio.Event().wait()
        raise AssertionError

    client = ApiClient(
        base_url="https://orders.test",
        transport=httpx.MockTransport(handler=wait_forever),
    )
    task = asyncio.create_task(coro=client.get(path="/orders")().run())
    await asyncio.wait_for(
        fut=started.wait(),
        timeout=3,
    )
    closer = asyncio.create_task(coro=client.close())
    task.cancel()
    with pytest.raises(expected_exception=asyncio.CancelledError):
        await task
    await asyncio.wait_for(
        fut=closer,
        timeout=3,
    )
