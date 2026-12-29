# Installation

Use Python 3.11 or later. The distribution is called **python-apicall**.
The import is `api_call`. The library requires HTTPX, Pydantic v2 and Tenacity.

## Try the release candidate

Once `0.1.0rc1` is available on TestPyPI, activate a fresh virtual environment
outside the checkout. Install the dependencies from PyPI first, then fetch
only the candidate wheel from TestPyPI.

```bash
python -m pip install --index-url https://pypi.org/simple/ \
    "httpx>=0.28.1,<1" "pydantic>=2,<3" "tenacity>=9.2.1,<10"
python -m pip install --no-deps --only-binary=:all: \
    --index-url https://test.pypi.org/simple/ python-apicall==0.1.0rc1
python -m pip check
python -c "import api_call; print(api_call.__version__)"
```

The last command should print `0.1.0rc1`.

## Work from a checkout

From the repository root, use [uv](https://docs.astral.sh/uv/) to create a
virtual environment and install the locked dependencies.

```bash
uv sync --locked
uv run python -c "import api_call; print(api_call.__version__)"
```

The version should read `0.1.0rc1`. Try the [quick start](quickstart.md)
from the same directory.

## Install into an existing application

Build a wheel in the checkout with `uv build --wheel`. In your application's
virtual environment, supply the path to the resulting file.

=== "pip"

    ```bash
    python -m pip install /path/to/dist/python_apicall-0.1.0rc1-py3-none-any.whl
    ```

=== "uv"

    ```bash
    uv pip install /path/to/dist/python_apicall-0.1.0rc1-py3-none-any.whl
    ```

The wheel contains the library and type information. The examples, test suite
and documentation tools stay in the checkout.

## Check compatibility

- Projects pinned to Pydantic v1 need to upgrade before installing this version.
- [Text GraphQL operations](../guide/graphql.md) work with the standard install.
  A [query builder](../cookbook/graphql-builders.md) is supplied by the application.
- Upgrading from `0.0.1` requires changing imports and operation definitions.
  See the [migration notes](../project/changelog.md).
