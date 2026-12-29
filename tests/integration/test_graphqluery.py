import asyncio
import json

import httpx
import pytest

from api_call import ApiClient


@pytest.mark.anyio
async def test_graphqluery_pages_and_ready_payload() -> None:
    """
    Реальный конструктор формирует отдельные страницы и сохраняет имя.
    """

    schema = pytest.importorskip(
        modname="graphqluery.fixtures.respondent_profile_adm"
    )
    model = schema.ProfileADMWithSession
    builder = schema.query(
        model=model,
        operation_name="Profiles",
    ).select(model.birthday)
    ready = builder.profiles(
        page=1,
        page_size=10,
    )
    pages: list[int] = []

    def respond(request: httpx.Request) -> httpx.Response:
        """
        Проверяет документ и переменные на границе HTTP.
        """

        payload = json.loads(s=request.content)
        assert payload["operationName"] == "Profiles"
        assert payload["query"] == ready.query
        page = payload["variables"]["page"]
        pages.append(page)
        return httpx.Response(
            status_code=200,
            json={"data": {"page": page}},
        )

    async with ApiClient(
        base_url="https://profiles.test",
        transport=httpx.MockTransport(handler=respond),
    ) as client:
        query = client.graphql(build=builder.profiles)
        fixed = client.graphql(build=lambda: ready)
        first, second = await asyncio.gather(
            query(
                page=1,
                page_size=10,
            ),
            query.arguments(
                page=2,
                page_size=10,
            ),
        )
        assert first.require_data() == {"page": 1}
        assert second.require_data() == {"page": 2}
        assert (await fixed()).require_data() == {"page": 1}
        assert sorted(pages) == [1, 1, 2]
