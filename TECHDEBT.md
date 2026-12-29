# Technical debt

| ID | Component | Priority | Issue | Resolution | Risk | Status |
|----|-----------|----------|-------|------------|------|--------|
| TD-001 | Tooling | LOW | Each run installed development tools on demand. | The `dev` group in `pyproject.toml` lists the tools, and `uv.lock` pins their versions. | Local and CI checks could produce different results. | resolved |
| TD-002 | RetryPolicy | MEDIUM | A retry could read a single-use stream twice. | Requests with files or streams bypass the retry loop. | A retry could send an incomplete or empty body. | resolved |

## Verification

- **TD-001.** [CI](.github/workflows/ci.yml) runs `uv sync --locked` and
  invokes Ruff, mypy, and pytest with `--no-sync`. The separate wheel
  consumer check installs mypy in its own environment.
- **TD-002.** [Transport](api_call/_transport.py) tells
  [send_with_retry](api_call/_retry.py) whether the request body can be
  replayed. The [retry tests](tests/integration/test_retries.py) cover
  streaming PUT requests and Tenacity's `TryAgain` exception. The
  [branching tests](tests/integration/test_fluent.py) verify that two
  branches cannot consume the same stream twice.
