# Changelog fragments

For each PR with changes to release, add a uniquely named Markdown fragment to
this directory with a note for consumers. List the affected components on the
first line, separated by spaces. For example:

```markdown
Components: ci-node-pnpm ci-bun-bun

Describe the behavior change and any migration steps.
```

Component names match the tag prefixes. The release PR turns fragments into
bullets in the component changelogs. Reusable workflow changelogs live under
`changelogs/`, and composite action changelogs live beside their `action.yml`.
When the release PR merges, CI uses the deleted fragments to identify the
components and the new changelog headings to determine the tags.

See [Versioning](../README.md#versioning) for the release procedure.

## Reuse in another repository

Use [this repository's release workflow](../.github/workflows/internal-release-tags.yml) as the
caller example. Replace the local `uses` path with
`4mbl/actions/.github/workflows/release-tags.yml@<sha>` and supply your
own `components` mapping from tag prefixes to Markdown changelog paths. If your
release branch differs from `main`, set the workflow's `release-branch` input
and match it in the caller's branch filters.

Enable **Allow GitHub Actions to create and approve pull requests** in the
calling repository so the workflow can open its release PR.
