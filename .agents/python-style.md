# Python style for python-apicall

Apply these rules to Python implementation and review in `api_call/`,
`tests/`, `examples/` and `scripts/`. They adapt the Python style contract
from the 20261215 `feature_task.md` preset. The examples, commands and rules
below work without a local copy of that preset.

## Scope and compatibility

- Check the entire Python file you change for line length, imports, unused
  names, collection types and modern annotations. Apply the remaining rules
  to new and changed code. In a review, report findings without editing.
- Check `requires-python`, the CI matrix and Ruff's target before choosing
  syntax. Keep Python 3.11 support. Preserve public signatures, return shapes,
  serialization, evaluation order and observable side effects.
- Keep formatting within the agreed scope. Report conflicts with project
  settings, the affected code, the risk and a concrete resolution. Obtain
  approval for exceptions, broad reformats, changes to CI or tool settings,
  and changes to supported Python versions. Record the scope and duration
  of any agreed exception in the task report.

## English docstrings and comments

- Write all new and revised docstrings and code comments in English. This
  includes tests, fixtures, examples, private helpers, overloads, protocols
  and inline explanations of suppressions. English replaces the preset's
  Russian language requirement. Exclude language-only `DOC101` findings from
  the verdict. Continue checking presence, layout and accuracy.
- Give each new or changed class, function and method a multiline docstring
  with opening and closing `"""` on separate lines. Leave exactly one blank
  line after it before the body, fields or `...`. Keep module docstrings in
  English too. Never enable Ruff `D202`.
- Describe the actual behavior. Keep helper and protocol descriptions brief.
  Document dataclasses and schema types at class level. Wrap text inside the
  docstring. Link requirement-specific implementations to the confirmed
  requirement and symbol where available. Report missing references instead
  of inventing paths. Keep machine-local paths out of published API docs.
- Explain the reason for a non-obvious choice in comments. Preserve fixtures,
  protocol values, external payloads and exact message text. Leave unrelated
  existing text alone unless the task includes translation.

## Formatting and control flow

- Limit every physical Python line to **80 characters**, including indentation,
  comments, docstrings, URLs and literals. Use spaces, LF and double quotes.
  Report indivisible exceptions by file and line. Avoid blanket suppressions.
- With two or more parameters, put each on its own line. Count `self`, `cls`,
  the bare `*`, `*args` and `**kwargs`. Keep separators such as `/` on their
  own lines in multiline signatures. End with a trailing comma and put the
  closing parenthesis on its own line before the return annotation or colon.
- Pass arguments by name whenever the actual signature and behavior allow,
  even for a single argument. Check wrappers, third-party libraries, mocks
  and type checkers. Preserve positional-only parameters before `/`, variadic
  arguments and calls whose semantics depend on position. For unpacking and
  unknown callables, verify equivalence before changing the call.
- With two or more explicit keyword arguments, put **every** argument on
  its own line, including positional ones. Use a final comma and a separate
  closing line. A single parameter or keyword argument may fit on one line.
- In list, set and dict comprehensions and generator expressions, separate
  the opening delimiter, element or key/value expression, each `for`, each
  `if` and the closing delimiter. If Ruff collapses a short comprehension,
  use a local `# fmt: skip` on its closing line.
- In production functions, separate logical phases with one blank line,
  including after a compound block or guard group before the next phase,
  between phases of a long loop and after it. Leave a blank line before a
  return following a compound block or multiple phases. Avoid consecutive
  blank lines. Keep related guards, assignments, branches and bookkeeping
  together. This phase rule excludes tests. The docstring rule covers tests.

```python
def select_pages(
    pages: list[int],
    *,
    minimum: int,
) -> list[int]:
    """
    Keep page numbers at or above the minimum in their original order.
    """

    return [
        page
        for page in pages
        if page >= minimum
    ]  # fmt: skip


selected = select_pages(
    pages=[1, 2, 3],
    minimum=2,
)
```

## Imports, names and types

- Use explicit imports everywhere, including under `TYPE_CHECKING`. Replace
  wildcard imports with the names actually used. Check collisions, cycles,
  registration effects and public re-exports. Preserve `__all__` and exports.
  Explain necessary side-effect imports and limit any suppression to the
  relevant line and rule.
- Remove unused imports, variables and safely removable parameters. Inspect
  unpacking, loop variables, module names and dynamic access. Keep required
  callbacks, protocols and keyword names. Preserve meaningful calls, awaits
  and exceptions. Use `_` for intentionally discarded values. Avoid dummy
  reads or renaming dead parameters just to silence a check.
- Use `T | None`, `A | B` and built-in generics such as `list[T]` throughout
  the module, including local, nested and quoted annotations. Check forward
  references, runtime type introspection and Pydantic compatibility.
- Parameterize every collection in signatures, including nested aliases,
  `Mapping`, `Sequence` and `Iterable`. Give each fixed tuple position a type.
  Use a `TypedDict` or existing model for known keys and precise key and
  value types for dynamic mappings. Distinguish missing keys from nulls.
- Trace every return branch to its consumers. Preserve field meaning, order,
  optionality and alternatives. Reuse semantic domain types when they clarify
  meaning. Keep ordinary primitives for values without a distinct role. Use
  `Any` or `object` only at genuinely dynamic boundaries and explain why the
  type is unknown. Preserve generic result typing for processor chains.
- Define shared types once in `api_call/_types.py` or their existing domain
  module. Keep type modules free of side effects and business operations.
  Preserve import paths. Use `TypeAlias` while Python 3.11 is supported.
  The `type Alias = ...` syntax requires Python 3.12 or later.
- Use `:=` or `match` only where they improve clarity. Verify short-circuiting,
  bindings, branch order, fallback behavior and the number of evaluations.

## Messages and logging

- Store API messages and required text in named constants such as
  `*_MESSAGE` or the project's equivalent. Share those constants with tests
  that assert the message. Preserve exact wording, punctuation and escaping.
- Wrap long literals using adjacent strings inside parentheses. Split at
  word or punctuation boundaries, preserving spaces. Avoid `+`, backslash
  continuations and split f-strings. Name indivisible URLs and media types.
- Use f-strings for interpolation, including log messages. Avoid percent
  substitution, `str.format()` and deferred positional logging arguments.
  Keep plain literals plain and structured fields separate. Preserve SQL
  parameters and external protocol placeholders.
- Check the real logger interface. In async code using structlog or a
  compatible wrapper, await its supported async method and preserve fields
  and exception details. Keep synchronous logging in synchronous code.

## Verification

Use the locked project environment. After edits, run `ruff format` with
`--line-length 80` on the agreed files only. In review use `--check` only.
Run the following checks from the repository root with dependencies installed.
The explicit options match CI even when local Ruff defaults differ.

```bash
uv run --no-sync ruff check --line-length 80 --extend-select ARG,E501 \
    api_call tests examples scripts
uv run --no-sync ruff format --check --line-length 80 \
    api_call tests examples scripts
uv run --no-sync mypy --strict api_call tests examples scripts
uv run --no-sync pytest -q
```

- Check the effective settings with `ruff check --show-settings`. Keep
  `E`, `W`, `F`, `I`, `B`, `C4`, `UP`, all of `ARG` and `E501` covered.
  Inspect suppressions and recheck affected files with `--ignore-noqa`
  and explicit selection of `F401,F403,F405,F841,ARG`. Check for stale
  suppressions with `RUF100`. Keep strict mypy and `unused-awaitable`.
- Count physical line lengths separately. Review signatures, keyword support,
  comprehensions, phase breaks, semantic types and English text manually.
  Ruff alone cannot verify these rules. Report checks, gaps and exceptions.
- When using the feature preset, follow its validation procedure. Use the
  pre-edit snapshot for development or `--audit` for existing code without
  a snapshot. Include tests and keep validation reports outside the checkout.
