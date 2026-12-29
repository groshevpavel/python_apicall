# python-apicall

[![CI](https://github.com/groshevpavel/python_apicall/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/groshevpavel/python_apicall/actions/workflows/ci.yml)
[![Documentation](https://github.com/groshevpavel/python_apicall/actions/workflows/docs.yml/badge.svg?branch=main)](https://groshevpavel.github.io/python_apicall/)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-6045dd)](https://groshevpavel.github.io/python_apicall/getting-started/installation/)
[![License MIT](https://img.shields.io/badge/license-MIT-087f72)](https://github.com/groshevpavel/python_apicall/blob/main/LICENSE)

Define a REST or GraphQL operation once. Call it with the values that change
and get back an HTTPX response, a GraphQL result or a validated Python object.

```python
from pydantic import BaseModel

from api_call import ApiClient
from api_call.processors import after


class Order(BaseModel):
    id: str


async def load_orders(base_url: str) -> list[Order]:
    async with ApiClient(base_url) as client:
        get_order = client.get("/orders/{order_id}").after(after.as_model(Order))
        return [await get_order(order_id=key) for key in (42, 43)]
```

The two calls share a session. You can also keep the client for the lifetime
of a service and call `await client.close()` at shutdown.

## Try it locally

Release candidate `0.1.0rc1` requires Python 3.11 or later, HTTPX, Pydantic v2
and Tenacity. From a checkout, use [uv](https://docs.astral.sh/uv/) to run a
complete REST and GraphQL example against an in-memory service.

```bash
uv sync --locked
uv run python examples/quickstart.py
```

The script prints `REST and GraphQL returned order 042`. No API key is required.
To use the package in another project, follow the [installation guide](https://groshevpavel.github.io/python_apicall/getting-started/installation/).
You can build a local wheel now. Once the candidate is available on TestPyPI,
install its dependencies from PyPI and only the candidate from TestPyPI.
The distribution is `python-apicall` and the import is `api_call`.

## Documentation

Start with the [quick start](https://groshevpavel.github.io/python_apicall/getting-started/quickstart/),
browse the [API reference](https://groshevpavel.github.io/python_apicall/reference/client/)
or preview the site locally with `uv run zensical serve`.

| Task | Guide |
| --- | --- |
| Bind path parameters, query strings and request bodies | [REST](https://groshevpavel.github.io/python_apicall/guide/rest/) · [Request builder](https://groshevpavel.github.io/python_apicall/guide/builder/) |
| Use GraphQL variables, builders and partial results | [GraphQL](https://groshevpavel.github.io/python_apicall/guide/graphql/) · [Builders](https://groshevpavel.github.io/python_apicall/cookbook/graphql-builders/) |
| Prepare headers and validate responses | [Processors](https://groshevpavel.github.io/python_apicall/guide/processors/) · [Pydantic](https://groshevpavel.github.io/python_apicall/guide/pydantic/) |
| Control failures and connection lifetime | [Errors](https://groshevpavel.github.io/python_apicall/guide/errors/) · [Retries](https://groshevpavel.github.io/python_apicall/guide/retries/) · [Lifecycle](https://groshevpavel.github.io/python_apicall/guide/lifecycle/) |
| Try a working integration | [Examples](https://github.com/groshevpavel/python_apicall/tree/main/examples) · [FastAPI](https://groshevpavel.github.io/python_apicall/cookbook/fastapi/) · [Testing](https://groshevpavel.github.io/python_apicall/cookbook/testing/) |

REST returns the raw response by default, including non-2xx statuses.
Retries are opt-in. The library never retries POST, PATCH, GraphQL, uploads
or streams. See the [limitations](https://groshevpavel.github.io/python_apicall/advanced/limitations/) before adopting it.

## Project

[Migration from 0.0.1](https://github.com/groshevpavel/python_apicall/blob/main/CHANGELOG.md) · [Contributing](https://github.com/groshevpavel/python_apicall/blob/main/CONTRIBUTING.md) ·
[Architecture](https://github.com/groshevpavel/python_apicall/blob/main/CONTEXT.md) · [Security](https://github.com/groshevpavel/python_apicall/blob/main/SECURITY.md) · [MIT license](https://github.com/groshevpavel/python_apicall/blob/main/LICENSE)
