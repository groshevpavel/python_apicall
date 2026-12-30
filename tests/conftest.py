import pytest


@pytest.fixture
def anyio_backend() -> str:
    """
    Run AnyIO tests on the asyncio backend used by the client.
    """

    return "asyncio"
