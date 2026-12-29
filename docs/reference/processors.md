# Processors

Import `before` and `after` from `api_call.processors`. The top-level
`api_call.preprocessors` and `api_call.postprocessors` names refer to the
same modules. For composition and ordering, see the [processor guide](../guide/processors.md).

The built-in processors and factories listed here take one positional-only
argument, as in `after.as_model(Order)` or `before.headers({"X-Region": "west"})`.
The exception is `before.request_id`, which also accepts `request=...`.

## Before sending

::: api_call.processors.before.headers.headers
    options:
      heading_level: 3

::: api_call.processors.before.bearer
    options:
      heading_level: 3

::: api_call.processors.before.request_id
    options:
      heading_level: 3

::: api_call.RequestSpec
    options:
      members: []

## After receiving

::: api_call.processors.after.raise_for_status
    options:
      heading_level: 3

::: api_call.processors.after.json
    options:
      heading_level: 3

::: api_call.processors.after.graphql.require_data
    options:
      heading_level: 3

::: api_call.processors.after.pick
    options:
      heading_level: 3

::: api_call.processors.after.as_model
    options:
      heading_level: 3

Write a [custom processor](../guide/custom-processors.md) for application-specific transformations.
