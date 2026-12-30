# python-apicall

[![CI](https://github.com/groshevpavel/python_apicall/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/groshevpavel/python_apicall/actions/workflows/ci.yml)
[![Documentation](https://github.com/groshevpavel/python_apicall/actions/workflows/docs.yml/badge.svg?branch=main)](https://groshevpavel.github.io/python_apicall/)
[![PyPI](https://img.shields.io/pypi/v/python-apicall)](https://pypi.org/project/python-apicall/)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-6045dd)](https://groshevpavel.github.io/python_apicall/getting-started/installation/)
[![License MIT](https://img.shields.io/badge/license-MIT-087f72)](https://github.com/groshevpavel/python_apicall/blob/main/LICENSE)

Define a REST or GraphQL operation once. Call it with the values that change
and get back an HTTPX response, a GraphQL result or a validated Python object.

## Install

Use Python 3.11 or later. Install `python-apicall` and import `api_call`.
Pip installs HTTPX, Pydantic v2 and Tenacity with the package.

```bash
python -m pip install python-apicall
```

For a fresh virtual environment or a local wheel, see the [installation guide](https://groshevpavel.github.io/python_apicall/getting-started/installation/).
If you're upgrading from `0.0.1`, review the [API changes in 0.1.0](https://github.com/groshevpavel/python_apicall/blob/main/CHANGELOG.md).

## Load orders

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

From a checkout, use [uv](https://docs.astral.sh/uv/) to run a
complete REST and GraphQL example against an in-memory service.

```bash
uv sync --locked
uv run python examples/quickstart.py
```

The script prints `REST and GraphQL returned order 042`. No API key is required.

## Try a real API

From the checkout, look up Japan and Germany with a GraphQL document and
a query builder. The script prints each capital and the languages spoken there.

```bash
uv run python examples/real_apis/countries.py --live
```

Explore [five runnable examples](examples/real_apis) for GitHub releases,
Open-Meteo weather, JSONPlaceholder posts, httpbin uploads and Countries
GraphQL. Each script shows help without `--live`. No key is required.
See the [real API guide](https://groshevpavel.github.io/python_apicall/real-apis/)
for expected results and offline tests.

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

[Contributing](https://github.com/groshevpavel/python_apicall/blob/main/CONTRIBUTING.md) ·
[Architecture](https://github.com/groshevpavel/python_apicall/blob/main/CONTEXT.md) · [Security](https://github.com/groshevpavel/python_apicall/blob/main/SECURITY.md) · [MIT license](https://github.com/groshevpavel/python_apicall/blob/main/LICENSE)
