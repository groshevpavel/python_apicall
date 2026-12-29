# Request lifecycle

Consider `await get_order(order_id=42).timeout(5)`. The operation already
knows the path, the response type and the client. The pending call adds
one ID and a timeout. Awaiting it starts execution.

![A request is prepared once. Only the HTTP exchange can repeat within the retry budget. The last response or exception ends the call.](../assets/lifecycle.svg){ .ap-diagram }

[View the Mermaid source](../assets/lifecycle.mmd)

## Before the first attempt

1. Claim the branch. A repeated await raises `RuntimeError`.
2. Fill the REST path and route fields, or construct the GraphQL payload.
   A query builder runs at this point.
3. Apply client, operation and call preprocessors in that order. Validate
   the final method, path, headers and body before sending.

## Across attempts

Only the transport exchange can repeat. The [retry policy](../guide/retries.md)
checks the method, replayability, failure type and remaining budget.
A request ID or token obtained in a preprocessor stays the same for all attempts.
A cancelled task stops the call.

## After the last attempt

REST passes the response to the first result processor, even on an error status.
GraphQL checks the HTTP status and validates the envelope first. Operation
postprocessors run before the per-call postprocessors. Any exception stops the
pipeline. Invalid JSON, schema errors and processor failures never cause a retry.

The call remains active through the last processor. A concurrent
[`close()`](../guide/lifecycle.md) waits for it to leave the pipeline.
