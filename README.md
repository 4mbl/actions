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

Each reusable workflow and action has its own `<component>/vYY.M.N` tags.
Workflow component prefixes match their filenames without the extension.
Action prefixes use their directory paths with `/` replaced by `-`, so
`changeset/pr-comment/action.yml` uses `changeset-pr-comment`.

Add a [changeset](.changeset/README.md) to each PR with changes to release.
When changesets land on `main`, GitHub Actions opens or updates the release
PR with the pending changesets and per-component notes under
`.releases/<component>/`. Merge that PR when the batch is ready. The release
workflow publishes the component tags at the PR's merge commit. If tagging
fails, rerun the release workflow from GitHub Actions.

Versions follow the UTC calendar independently for each component. `YY` is
the two-digit year, `M` is the unpadded month, and `N` starts at `0` each
month. For example, a component's first January 2027 release is `27.1.0`,
the next January release is `27.1.1`, and the first February release is
`27.2.0`.

The release PR refreshes on pushes to `main` and at the start of each UTC
month. Merging publishes the versions shown in the PR.

Automatic preparation uses the repository's **Allow GitHub Actions to create
and approve pull requests** setting.

## Workflows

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

## Actions

### `changeset/pr-comment`

```yaml
uses: 4mbl/actions/changeset/pr-comment@<sha> # changeset-pr-comment/v<version>
env:
  GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
```

This is the underlying action for the [`changeset-comment`](#changeset-comment) workflow. Using the workflow is recommended since it requires less setup and is easier to maintain.
