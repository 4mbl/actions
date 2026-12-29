# Changesets

For each PR with changes to release, add a Markdown file in this directory with
a unique name and a note for consumers. List the affected components on the
first line, separated by spaces. For example:

```markdown
Components: ci-node-pnpm ci-bun-bun

- Describe the behavior change and any migration steps.
```

Component names match the tag prefixes. Pending changesets are collected into
per-component release notes in the automatically updated release PR. See
[Versioning](../README.md#versioning) for the release procedure.
