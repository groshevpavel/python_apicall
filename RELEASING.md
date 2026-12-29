# Releasing python-apicall

[Release](.github/workflows/release.yml) is the only workflow that publishes
Python packages. Use **Run workflow** on the reviewed commit for a rehearsal.
It runs CI and uploads the checked distributions as a GitHub Actions artifact.
It cannot publish to an index, even when run manually on a tag.

## Routing

| Event | Required package version | Result |
| --- | --- | --- |
| Manual dispatch | Current version, including a development build | Checks and downloadable artifacts only |
| New tag `v0.1.0rc1` | `0.1.0rc1` | TestPyPI |
| New tag `v0.1.0` | `0.1.0` | PyPI, then a GitHub Release with both archives |

Only tags of the form `vX.Y.ZrcN` and `vX.Y.Z` can publish. The tagged commit
must belong to the history of `main`. Creating a tag starts the workflow.
Pushing a branch, updating an existing tag or deleting one cannot publish.

## One-time setup

1. Enable GitHub Actions. Choose **GitHub Actions** as the GitHub Pages
   source, run [Documentation](.github/workflows/docs.yml) on `main` and
   verify the public pages before distributing links.
2. Restrict creation, editing and deletion of `v*` tags to release maintainers.
   Review changes to workflows before they reach `main`.
3. Configure distinct GitHub environments named `testpypi` and `pypi`.
   Allow deployment from release tags only. Enable approval by a release
   maintainer where supported. Check the commit, tag and hashes before approval.
4. Configure [Trusted Publishing](https://docs.pypi.org/trusted-publishers/using-a-publisher/)
   separately at [TestPyPI](https://test.pypi.org/manage/account/publishing/)
   and [PyPI](https://pypi.org/manage/account/publishing/). For a new project
   use a [pending publisher](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/).
   For an existing project, configure the publisher in its settings.

| Setting | TestPyPI | PyPI |
| --- | --- | --- |
| Project | `python-apicall` | `python-apicall` |
| Owner | `groshevpavel` | `groshevpavel` |
| Repository | `python_apicall` | `python_apicall` |
| Workflow filename | `release.yml` | `release.yml` |
| Environment | `testpypi` | `pypi` |

Only the two publishing jobs request an OIDC identity. Neither job checks
out the repository or runs project code. The GitHub Release job has separate
permission to attach the same files after PyPI publication. No PyPI API token
is needed.

## Prepare a version

1. Set `__version__` in [api_call/__init__.py](api_call/__init__.py).
   Update the changelog, installation examples and the documentation version
   badge. For the public release, include the standard PyPI installation
   command in the README and confirm the license notice.
2. Run `uv lock --check` and the [contributor checks](CONTRIBUTING.md).
   Confirm the repository, documentation and issue links in the README
   and built distribution metadata.
3. Rehearse locally in a clean checkout with an empty `dist/` directory.
   Move any previous distributions elsewhere before starting. The release
   check expects exactly two files, including hidden files in its count.

```bash
uv sync --locked --python 3.12
uv build --no-create-gitignore
uvx --from twine==7.0.0 twine check --strict dist/*
version=$(uv run --no-sync python -c "import api_call; print(api_call.__version__)")
uv run --no-sync python -I scripts/check_release.py "$version"
```

The last command prints `check`. To test the route for a candidate or stable
build locally, append `--tag "v$version"` to that command. The script only
reads the archives. A tagged development version fails validation.

## Rehearse and publish

- Start with a candidate such as `0.1.0rc1`. After review and a successful
  manual run on `main`, create its matching tag. Verify the resulting
  TestPyPI files and compare their SHA-256 values with the workflow summary.
- Install the candidate in a fresh environment outside the checkout.
  Resolve dependencies from PyPI, then fetch only the candidate from TestPyPI.

```bash
python -m pip install "httpx>=0.28.1,<1" "pydantic>=2,<3" "tenacity>=9.2.1,<10"
python -m pip install --no-deps --index-url https://test.pypi.org/simple/ python-apicall==0.1.0rc1
python -m pip check
python -c "import api_call; print(api_call.__version__)"
```

Run the [quick start](examples/quickstart.py) with that interpreter and
confirm that both protocols return order 042. Prepare the final version in a
separate reviewed commit. Repeat the checks, then create its stable tag.
Verify the PyPI page, a clean installation from the default index, the
GitHub Release assets and the public documentation.

## Recover from failure

Check both archives on the destination index before retrying a failed
publication. Never move a published tag or reuse a version for changed
files. If PyPI succeeded and attaching the GitHub Release failed, rerun
only the failed GitHub Release job while its original artifact is available.
Use a new version for corrected distributions.
