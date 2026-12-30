# Installation

Use Python 3.11 or later. The distribution is called **python-apicall**.
The import is `api_call`. The library requires HTTPX, Pydantic v2 and Tenacity.

## Install from PyPI

Create a fresh virtual environment outside the checkout and activate it.

=== "macOS and Linux"

    ```bash
    python3 -m venv .venv
    source .venv/bin/activate
    ```

=== "Windows PowerShell"

    ```powershell
    py -m venv .venv
    .\.venv\Scripts\Activate.ps1
    ```

Install the package and check the dependencies and imported version.

```bash
python -m pip install python-apicall
python -m pip check
python -c "import api_call; print(api_call.__version__)"
```

The last command prints the installed version. The stable PyPI release is
`0.1.0`. The `0.1.1rc1` candidate is for testing on TestPyPI.

## Work from a checkout

From the repository root, use [uv](https://docs.astral.sh/uv/) to create a
virtual environment and install the locked dependencies.

```bash
uv sync --locked
uv run python -c "import api_call; print(api_call.__version__)"
```

The version should read `0.1.1rc1`. Try the [quick start](quickstart.md)
from the same directory.

## Install into an existing application

Build a wheel in the checkout with `uv build --wheel`. In your application's
virtual environment, supply the path to the resulting file.

=== "pip"

    ```bash
    python -m pip install /path/to/dist/python_apicall-0.1.1rc1-py3-none-any.whl
    ```

=== "uv"

    ```bash
    uv pip install /path/to/dist/python_apicall-0.1.1rc1-py3-none-any.whl
    ```

The wheel contains the library and type information. The examples, test suite
and documentation tools stay in the checkout.

## Check compatibility

- Projects pinned to Pydantic v1 need to upgrade before installing this version.
- [Text GraphQL operations](../guide/graphql.md) work with the standard install.
  A [query builder](../cookbook/graphql-builders.md) is supplied by the application.
- Upgrading from `0.0.1` requires changing imports and operation definitions.
  See the [migration notes](../project/changelog.md).
