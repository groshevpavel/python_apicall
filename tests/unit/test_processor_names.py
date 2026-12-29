"""Публичные импорты процессоров и имена настроек."""

from importlib.util import find_spec
from inspect import signature

import pytest

from api_call import ApiClient, postprocessors, preprocessors, processors
from api_call.processors import after, before
from api_call.processors.after import (
    as_model,
    graphql,
    json,
    pick,
    raise_for_status,
)
from api_call.processors.after.graphql import require_data
from api_call.processors.before import bearer, headers, request_id


def test_processor_modules() -> None:
    """
    Оба пути ведут к одним и тем же модулям и функциям.
    """

    assert before is processors.before is preprocessors
    assert after is processors.after is postprocessors
    assert set(processors.__all__) == {"before", "after"}
    assert set(before.__all__) == {"bearer", "headers", "request_id"}
    assert set(after.__all__) == {
        "as_model",
        "graphql",
        "json",
        "pick",
        "raise_for_status",
    }
    assert graphql.__all__ == ["require_data"]
    assert bearer is preprocessors.bearer
    assert headers is preprocessors.headers
    assert request_id is preprocessors.request_id
    assert as_model is postprocessors.as_model
    assert json is postprocessors.json
    assert pick is postprocessors.pick
    assert raise_for_status is postprocessors.raise_for_status
    assert graphql is postprocessors.graphql
    assert require_data is postprocessors.graphql.require_data
    assert find_spec(name="api_call.pre") is None
    assert find_spec(name="api_call.post") is None


@pytest.mark.anyio
async def test_only_long_processor_configuration_names() -> None:
    """
    Короткие имена доступны только как методы операций и вызовов.
    """

    async with ApiClient(base_url="https://orders.test") as client:
        for factory in (ApiClient, client.post, client.graphql):
            names = signature(obj=factory).parameters
            assert "preprocessors" in names
            assert "before" not in names
            assert "after" not in names
            if factory is not ApiClient:
                assert "postprocessors" in names
