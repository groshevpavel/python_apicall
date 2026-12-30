# Read GitHub releases

List up to four version tags from the Requests project using
[GitHub's releases endpoint](https://docs.github.com/en/rest/releases/releases#list-releases).
Start with anonymous access. Copy the [complete script](#complete-script)
and run it in the directory where you saved it.

```bash
python github.py --live
```

Each result line contains `psf/requests` and a tag name. For example, a
release tagged `v2.32.3` would print `psf/requests: v2.32.3`. The tags change
as releases are published. A shared IP address can run out of anonymous
requests before the first page loads.

## Fetch the second page only if needed

The operation uses `/repos/{owner}/{repo}/releases`. The client sets the
`Accept` header for both pages. The call adds the
[API version](https://docs.github.com/en/rest/about-the-rest-api/api-versions).
Here is the body of the pagination loop that builds and sends one request.

```python
--8<-- "examples/real_apis/github.py:call"
```

The first page can use the client's `RetryPolicy` for up to two attempts.
The second page is optional. `.retry(None)` gives it one attempt without
changing the operation. A page with fewer than two items ends the loop early.

## Inspect the status before parsing the list

A successful response is an array. A GitHub error can be an object instead.
The script checks the raw response before passing it to a reusable
`after.as_model(list[Release])` processor.

- On the first page, HTTP 429 can trigger one retry within the time budget.
  If the final status is 429, or 403 with `X-RateLimit-Remaining: 0`, the script prints
  `Rate limit reached. Wait for the quota to reset.` and stops paginating.
  Follow [GitHub's rate limit guidance](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)
  before running it again.
- HTTP 404 produces `Repository not found.`. Check the owner, repository
  name and access rights.
- Other unsuccessful statuses, including a 403 without the exhausted
  quota header, raise [`ApiError`](../guide/errors.md).

For authenticated access, have your secret manager set `APICALL_GITHUB_TOKEN`
in the process environment and run `python github.py --live --with-token`.
Only that combination reads the variable. The [Bearer provider](../guide/authentication.md)
adds the header to the release operation. Keep the token out of the
source code, command line and logs.

## Complete script

Save this file as `github.py` or open the [source on GitHub](https://github.com/groshevpavel/python_apicall/blob/main/examples/real_apis/github.py).

```python
--8<-- "examples/real_apis/github.py"
```
