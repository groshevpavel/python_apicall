# Technical Debt

| ID | Component | Priority | Description | Proposed Solution | Risk | Status |
|----|-----------|----------|-------------|-------------------|------|--------|
| TD-001 | Tooling | LOW | Test, lint, and type-check tools are not declared in a project dependency group; CI installs them ephemerally with `uv run --with`. | Add a locked development dependency group after approval of the supported tool versions. | Local and CI commands can resolve different tool versions. | planned |
| TD-002 | RetryPolicy | MEDIUM | Retrying an idempotent request with a one-shot streaming body may not be safe because the body cannot be replayed. | Detect non-replayable request bodies or require a replayable body factory for retries. | A retry can send an incomplete or empty body. | open |
