# Limitations

Check these constraints before choosing an integration strategy.

## Transport

- The client uses asyncio. A client is tied to one event loop and cannot
  be reopened after shutdown.
- The built-in transport ignores proxy environment variables, disables
  redirects and discards server cookies between calls.
- Responses are buffered in memory. Use a dedicated streaming client for
  large downloads or server-sent events.
- The seven [HTTP factories](../reference/rest.md) cover standard REST
  methods. Arbitrary verbs and absolute per-call URLs are unsupported.

## GraphQL

Queries and mutations use JSON over HTTP POST. Subscriptions, schema
introspection tooling and code generation are outside the library.
Applications supply the document or a [builder](../cookbook/graphql-builders.md).
The client validates the response envelope. Use your own models to validate
the application data inside it.

## Reliability

A timeout can leave the outcome of a write unknown. POST, PATCH, GraphQL,
files and streams are never retried by the library. Reconcile uncertain
writes using the upstream service's own guarantees.

Processors run once per call. If an API needs a different signature for
each attempt, disable internal retries and design a service-specific
request policy. See [retry configuration](../reference/retry.md).
