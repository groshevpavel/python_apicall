---
title: Overview
description: Reuse the same Python operation across async calls. Try REST and GraphQL with a local mock service.
---

<div class="ap-hero" markdown="1">

<span class="ap-context">Getting started <span aria-hidden="true">›</span> **Overview**</span>

# python-apicall

Reusable async REST and GraphQL operations for Python. Define a request once and pass only the values that change.

[Quick start →](getting-started/quickstart.md){ .md-button .md-button--primary }
[Installation](getting-started/installation.md){ .md-button }

</div>

## One client, two protocols

Choose an operation to see how a response becomes a Pydantic model. Both examples use the client and the `Order` model from the [quick start](getting-started/quickstart.md).

=== "REST"

    ```python
    --8<-- "examples/quickstart.py:rest"
    ```

    **Result** &nbsp; `Order(id='042')`

=== "GraphQL"

    ```python
    --8<-- "examples/quickstart.py:graphql"
    ```

    **Result** &nbsp; `[Order(id='042')]`

[Run the local example →](getting-started/quickstart.md) ·
[Try five real APIs →](real-apis/index.md)

## Explore the library

<div class="grid cards" markdown>

-   **Build a request**

    ---

    Separate path parameters, query strings, headers and JSON when names collide.

    [Request builder →](guide/builder.md)

-   **Transform a response**

    ---

    Select a field, validate a list of models or write a custom processor.

    [Processors →](guide/processors.md)

-   **Handle a failure**

    ---

    Tell a transport error from a bad response and decide which requests to retry.

    [Error handling →](guide/errors.md)

-   **Integrate a service**

    ---

    Share a client across tasks, close it on shutdown and test calls in isolation.

    [FastAPI recipe →](cookbook/fastapi.md)

</div>

## Look up an API

Start with [ApiClient](reference/client.md), inspect the [per-call methods](reference/pending.md)
or browse [built-in processors](reference/processors.md).
See [what changed in 0.1.1rc1](project/changelog.md).
