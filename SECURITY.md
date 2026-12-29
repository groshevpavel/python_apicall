# Security

## Report a vulnerability

Use the repository's [Security tab](https://github.com/groshevpavel/python_apicall/security)
to look for a private reporting option. If it is unavailable, open a public
issue requesting a private contact channel. Keep the affected endpoint,
reproduction steps and sensitive details out of the public issue.

In a private report, include the package and Python versions, the expected
and observed behavior, and a minimal reproduction with dummy data. Replace
credentials and personal data with synthetic values.

## Integrate safely

- Choose a trusted base URL and keep TLS verification enabled. Treat a custom
  transport as part of your application's trust boundary.
- Scope clients to an authentication context. Fetch credentials through a
  provider and keep per-user headers on the individual call.
- Avoid logging authorization headers, cookies, query strings, variables,
  raw responses and model validation inputs. Check HTTP client logs as well.
- Confirm that a write can be replayed safely before enabling retries for
  PUT or DELETE. An interrupted request may already have reached the server.
