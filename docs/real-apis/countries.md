# Look up countries with GraphQL

Get the capital and languages of Japan and Germany from the public
[Countries API](https://github.com/trevorblades/countries). Compare a
plain GraphQL document with a small builder that implements the same query.

Copy the [complete script](#complete-script) and run it from its directory.

```bash
python countries.py --live
```

The two lines summarize three HTTP requests. The last request verifies
that the builder returns the same country as the original document.

```text
Japan: Tokyo (Japanese)
Germany: Berlin (German)
```

## Decide where to handle GraphQL errors

The server accepts POST at the root, so this operation sets `path="/"`.
The query declares a variable named `$code`. The short form
`await query(code="JP")` sends `{"code": "JP"}` as the variables object.

```python
--8<-- "examples/real_apis/countries.py:call"
```

The first call returns a `GraphQLResult`. `require_data()` inspects the
existing response locally. It raises `GraphQLError` if the server reported
any errors or data is unavailable. Otherwise it returns the entire data
object. Selecting `"country"` and validating it are separate steps.

The derived operation `lookup` performs all three steps automatically.
`await lookup.variables(code="DE")` returns a `Country` model. If the
application can use [partial data](../guide/graphql.md#try-a-partial-response-offline),
keep the original operation and inspect `result.data` and `result.errors`
together.

## Use a builder for the same query

`CountryQuery` creates a fresh `payload` containing `query`, `operationName`
and `variables`. The script uses `client.graphql(path="/", build=CountryQuery)`
and passes `code="JP"` through `.arguments()`. The builder owns the
operation name and maps Python arguments to GraphQL variables.

The document and builder are alternatives. Choose one for normal use.
Running both sends two separate requests for Japan. A
[third-party builder](../cookbook/graphql-builders.md) can supply the
same payload without changing the response processors.

This example expects both countries and their capitals to exist. When
accepting arbitrary codes, handle a null `country` or `capital` before
assuming a complete record. An error-free GraphQL response can still
contain null fields.

## Complete script

Save this file as `countries.py` or open the [source on GitHub](https://github.com/groshevpavel/python_apicall/blob/main/examples/real_apis/countries.py).

```python
--8<-- "examples/real_apis/countries.py"
```
