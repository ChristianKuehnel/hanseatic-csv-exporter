# Releasing to PyPI

[`pyproject.toml`](../pyproject.toml) is the source of truth for the package
version. The first release is `0.1.0`, tagged `v0.1.0`. For later releases,
update the version and [changelog](../CHANGELOG.md) in a PR before tagging.

## One-time setup

1. In GitHub **Settings → Environments**, create `pypi` and `testpypi` before
   trying to publish. A workflow referencing a missing environment would
   create it without protection rules.
   - **`pypi`**: Allow only tags matching `v*` under **Selected branches and
     tags**. Add `ChristianKuehnel` as a **Required reviewer** and leave
     **Prevent self-review** unchecked while there is only one reviewer.
     Disable **Allow administrators to bypass configured protection rules**
     if every upload should go through the approval prompt.
   - **`testpypi`**: Allow only the `main` branch, with no approval required.
2. In GitHub **Settings → Rules → Rulesets**, protect `v*` tags so only
   maintainers can create them. Restrict changes to published tags.
3. Register a pending Trusted Publisher on
   [TestPyPI](https://test.pypi.org/manage/account/publishing/) and
   [PyPI](https://pypi.org/manage/account/publishing/) using the values below.
   The services have separate accounts. If the project already exists on
   either index, add the publisher in that project's settings instead. No
   GitHub secret or PyPI API token is needed.

   | Setting | TestPyPI | PyPI |
   |---|---|---|
   | PyPI project name | `hanseatic-export` | `hanseatic-export` |
   | GitHub owner | `ChristianKuehnel` | `ChristianKuehnel` |
   | Repository | `hanseatic-csv-exporter` | `hanseatic-csv-exporter` |
   | Workflow filename | `release.yml` | `release.yml` |
   | Environment | `testpypi` | `pypi` |

   A pending publisher does not reserve the project name. The first successful
   upload creates the project on that index.

## Rehearse on TestPyPI

1. Merge the release changes into `main` and wait for CI to pass.
2. In **Actions → Release → Run workflow**, select `main`. This manual run
   only publishes to TestPyPI. Check that the release workflow runs CI on
   that commit and checks and installs both the built wheel and source
   distribution before uploading.
3. Record the commit SHA shown on the successful workflow run. In a clean
   Python 3.11+ environment, install the dependencies from PyPI
   first, then install the package from TestPyPI without dependency resolution.
   This keeps the two indexes separate. Adjust the version for later releases.

   ```sh
   python -m pip install --index-url https://pypi.org/simple/ 'requests>=2.32.4,<3' 'simplejson>=3.19,<4'
   python -m pip install --index-url https://test.pypi.org/simple/ --no-deps hanseatic-export==0.1.0
   python -m pip check
   hanseatic-export --help
   ```

   TestPyPI won't let you overwrite a successfully uploaded file. If you
   need to rehearse with changed artifacts, use a new version.

## Publish to PyPI

1. Use the commit SHA from the successful TestPyPI rehearsal, not a newer
   tip of `main`. Run the following from the checkout with Python 3.11 or
   newer. It reads the version from the same commit it tags.

   ```sh
   (
     set -eu
     git fetch origin main
     commit=REPLACE_WITH_REHEARSED_COMMIT_SHA
     git merge-base --is-ancestor "$commit" origin/main
     tag=$(git show "$commit:pyproject.toml" | python3 -c \
       'import sys, tomllib; print("v" + tomllib.load(sys.stdin.buffer)["project"]["version"])')
     git tag -a "$tag" "$commit" -m "Release $tag"
     git push origin "refs/tags/$tag"
   )
   ```

2. Open the **Release** workflow run for the tag. Confirm that the tag, commit,
   CI checks, and package build all look right. Choose **Review deployments →
   pypi → Approve and deploy**. The publish job uploads the checked artifacts
   to PyPI without rebuilding them.
3. In a fresh environment, run `python -m pip install hanseatic-export==0.1.0`
   and `hanseatic-export --help` from outside the checkout. After this works,
   make the PyPI install command the default in the quickstart and optionally
   create a GitHub Release from the existing tag using the changelog.

The smoke tests do not contact the bank. If a bad release reaches PyPI,
[yank](https://docs.pypi.org/project-management/yanking/) it and publish a
corrected version with a new tag. Do not move a public tag or reuse an uploaded
filename.
