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
components and the new changelog headings to determine the tags. Merge the
release PR after it refreshes against the latest release branch. CI closes the
release PR when all pending fragments are withdrawn. If the merged files or
deleted fragments differ from the reviewed release PR, revert the release
PR to restore its fragments and merge the newly generated release PR.

See [Versioning](../README.md#versioning) for the release procedure.
