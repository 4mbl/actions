# 4mbl/actions

Reusable GitHub Actions.

## Tips

- Setup Dependabot or similar tool to automatically update GitHub Actions.

  ```yaml
  # .github/dependabot.yml
  version: 2

  updates:
    - package-ecosystem: 'github-actions'
      directory: '/'
      schedule:
        interval: 'weekly'
  ```

- Pin action and workflow versions to specific commit SHAs.

  ```yaml
   - name: Checkout repository
       uses: actions/checkout@08c6903cd8c0fde910a37f88322edcfb5dd907a8 # v5.0.0
  ```

  You can do this easily with [`pinact`](https://github.com/suzuki-shunsuke/pinact). Just set the specifier to a major version like `actions/checkout@v5`, and execute `pinact run` to pin to the version hash. You can then use dependabot to update the action periodically.

## Versioning

Each reusable workflow and action has its own version tags. Workflow component prefixes match their filenames. Actions use their directory paths with `/` replaced by `-`, so `changeset/pr-comment/action.yml` uses `changeset-pr-comment`.

Tags use `<component>/vYY.M.N` format: a two-digit year, an unpadded UTC month, and a release number that starts at `0` each month for each component. Components can skip months with no releases. For example:

- `ci-node-pnpm/v26.9.0` - first September release
- `ci-node-pnpm/v26.9.1` - second September release
- `ci-node-pnpm/v26.10.0` - first October release

Breaking changes can ship in any release. When possible, we save changes that require consumer updates for the first release of the following year.

Add a [changelog fragment](.changelog-fragments/README.md) to each PR with changes to release.
GitHub Actions collects pending fragments on `main` into a release PR.
Merge that PR to publish the component tags.

## Workflows

Start with `os: ubuntu-slim` for short CI jobs in private repositories. The
Node.js, Bun, and Python CI workflows accept this input and use `ubuntu-latest`
when it is omitted. Choose `ubuntu-latest` if your job needs more CPU or memory,
tools absent from the slim image, or more than 15 minutes.

See [GitHub-hosted runner limits](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
and [runner pricing](https://docs.github.com/en/billing/reference/actions-runner-pricing).

### `ci-node-pnpm`

```yaml
# .github/workflows/ci.yml

name: CI

on:
  push:
    branches:
      - '**'
  workflow_dispatch:

jobs:
  ci:
    name: Node.js
    uses: 4mbl/actions/.github/workflows/ci-node-pnpm.yaml@<sha> # ci-node-pnpm/v<version>
    with:
      os: ubuntu-slim
```

Additionally, set the runtime and package manager versions in `devEngines` in `package.json`.

```json
{
  "devEngines": {
    "runtime": {
      "name": "node",
      "version": "24.x",
      "onFail": "download"
    },
    "packageManager": {
      "name": "pnpm",
      "version": "11.x",
      "onFail": "download"
    }
  }
}
```

If you need to enforce successful CI runs, you can use the `Node.js / Report results` check in GitHub branch protection rules.

### `ci-python-uv`

Commit `uv.lock` and include the dependencies for your enabled checks in the default dependency groups. The workflow runs Ruff formatting and lint checks, mypy on `src/`, pytest on `tests/`, and `uv build` for each requested Python version.

```yaml
# .github/workflows/ci.yml

name: CI

on:
  push:
    branches:
      - '**'
  workflow_dispatch:

jobs:
  ci:
    uses: 4mbl/actions/.github/workflows/ci-python-uv.yml@<sha> # ci-python-uv/v<version>
    with:
      os: ubuntu-slim
      python-versions: '["3.13", "3.14"]'
      wheel-imports: my_package
```

Use `disable-steps` with a JSON array of `format`, `lint`, `typecheck`, `test`, or `build` to skip checks. Set `wheel-imports` to a space-separated list of modules to verify in the built wheel.

### `changeset-comment`

```yaml
# .github/workflows/changeset-comment.yml

name: Changeset PR Comment

on:
  pull_request:
    types: [opened, synchronize, reopened]

jobs:
  check-changesets:
    uses: 4mbl/actions/.github/workflows/changeset-comment.yml@<sha> # changeset-comment/v<version>
```

The underlying action is [`changeset/pr-comment`](#changesetpr-comment).

### `release-tags`

Automatically opens and refreshes a release PR for repositories that publish
GitHub Actions or reusable workflows. Merge the release PR to publish
calendar-versioned tags for the affected components.

```yaml
# .github/workflows/release.yml

name: Release

on:
  push:
    branches:
      - main
  schedule:
    - cron: '17 0 1 * *'

jobs:
  release:
    permissions:
      contents: write
      pull-requests: write
    uses: 4mbl/actions/.github/workflows/release-tags.yml@<sha>
    with:
      components: '{"my-action": "my-action/CHANGELOG.md", "ci": "changelogs/ci.md"}'
```

Use one release pipeline per repository. The `components` input maps tag
prefixes to Markdown changelog paths.
Add a [changelog fragment](.changelog-fragments/README.md) for each PR with
changes to release, using those prefixes in its `Components:` line.
The monthly schedule refreshes an open release PR when the UTC month changes.

If you release from a branch other than `main`, set the `release-branch` input
and update the push branch filter. Enable **Allow GitHub Actions to create and
approve pull requests** in the calling repository so the workflow can open the
release PR.

## Actions

### `changeset/pr-comment`

```yaml
uses: 4mbl/actions/changeset/pr-comment@<sha> # changeset-pr-comment/v<version>
env:
  GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
```

This is the underlying action for the [`changeset-comment`](#changeset-comment) workflow. Using the workflow is recommended since it requires less setup and is easier to maintain.
