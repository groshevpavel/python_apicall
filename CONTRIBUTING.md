# Contributing

## Set up a checkout

Install Python 3.11 or later and [uv](https://docs.astral.sh/uv/).
Run these commands at the repository root. The default development environment
includes both the test tools and the documentation tools.

```bash
uv sync --locked
uv run python examples/quickstart.py
uv run pytest -q
uv run ruff check --line-length 80 --extend-select ARG,E501 api_call tests examples scripts
uv run ruff format --check --line-length 80 api_call tests examples scripts
uv run mypy --strict api_call tests examples scripts
```

The optional GraphQLuery integration test skips when the application-provided
builder is absent. See `CONTEXT.md` in the repository for the separate check.

## Preview the documentation

```bash
uv run zensical serve
```

Open the local address printed by Zensical. Markdown pages live in `docs/`,
navigation and plugin settings in `zensical.toml`, and the custom theme in
`docs/assets/`. The API reference uses Python signatures and docstrings.
Edit the original script in `examples/` when a page includes a runnable snippet.

The request lifecycle diagram uses the Mermaid source in
`docs/assets/lifecycle.mmd`. When the flow changes, export it again as
`docs/assets/lifecycle.svg` with Mermaid 12 and HTML labels disabled.
The static image keeps the diagram available without a third-party script.

Before submitting a change, build the static site and check its local links.

```bash
uv run zensical build --clean --strict
uv run python scripts/check_docs.py
```

## Submit a change

Describe the user-visible behavior and include a regression test with a mock
transport. Keep examples independent of credentials and external services.
Update the guide, reference and changelog when the public contract changes.
Use the private reporting process in `SECURITY.md` for vulnerabilities.
