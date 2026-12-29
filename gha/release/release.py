#!/usr/bin/env python3
"""Prepare component release notes and tag merged release PRs."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess

FRAGMENTS = Path(".changelog-fragments")
FRONT_MATTER = re.compile(r"\A---[ \t]*\n.*?^(?:---|\.\.\.)[ \t]*(?:\n|\Z)", re.MULTILINE | re.DOTALL)
VERSION = r"[0-9]{2}\.(?:[1-9]|1[0-2])\.(?:0|[1-9][0-9]*)"
RELEASE_HEADING = re.compile(rf"^## v({VERSION})$", re.MULTILINE)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare_command = commands.add_parser("prepare")
    prepare_command.add_argument("--pr-body-file", type=Path)
    commands.add_parser("publish")
    args = parser.parse_args()
    changelogs = load_changelogs(os.environ.get("RELEASE_COMPONENTS", ""))

    if args.command == "prepare":
        body = prepare(changelogs)
        if body and args.pr_body_file:
            args.pr_body_file.write_text(body, encoding="utf-8")
    else:
        publish(changelogs)


def prepare(changelogs):
    fragments = sorted(
        path for path in FRAGMENTS.glob("*.md") if path.name != "README.md"
    )
    if not fragments:
        print("No pending fragments.")
        return

    notes = {}
    for path in fragments:
        components, body = parse_fragment(path, path.read_text(encoding="utf-8"), changelogs)
        first, *continuation = body.splitlines()
        indented = [f"  {line}" if line else "" for line in continuation]
        entry = "\n".join([f"- {first}", *indented])
        for component in components:
            notes.setdefault(component, []).append(entry)

    release_date = datetime.now(timezone.utc).date()
    releases = [
        "Merge this PR to publish the component versions listed below.",
        "# Releases",
    ]
    for component, entries in sorted(notes.items()):
        path = changelogs[component]
        header, history = changelog_sections(read_changelog(path), component)
        version = next_version(component, release_date, history)
        changes = "\n\n".join(entries)
        release = f"## v{version}\n\n{changes}"
        releases.append(f"## {component}/v{version}\n\n{changes}")
        sections = [*header, release]
        if history := history.strip():
            sections.append(history)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n\n".join(sections) + "\n", encoding="utf-8")
        print(path)

    for path in fragments:
        path.unlink()

    return "\n\n".join(releases) + "\n"


def publish(changelogs):
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    branch = os.environ.get("RELEASE_BRANCH", "main")
    if event["ref"] != f"refs/heads/{branch}" or any(
        event[key] for key in ("created", "deleted", "forced")
    ):
        raise SystemExit(f"Publishing requires an ordinary push to {branch}.")

    target = event["after"]
    if target != output("git", "rev-parse", "HEAD").strip():
        raise SystemExit("Checkout must match the pushed commit.")

    repository = os.environ["GITHUB_REPOSITORY"]
    commits = output("git", "rev-list", "--first-parent", "--reverse", f"{event['before']}..{target}")
    for commit in commits.splitlines():
        fragments = deleted_fragments(commit)
        if not fragments and not output(
            "git", "diff", "--name-only", f"{commit}^", commit, "--",
            *(str(path) for path in changelogs.values()),
        ):
            continue

        reviewed = reviewed_release_head(repository, branch, commit)
        if reviewed:
            publish_release(changelogs, commit, reviewed, fragments)


def deleted_fragments(commit):
    deleted = output(
        "git", "diff", "--no-renames", "--diff-filter=D", "--name-only", "-z",
        f"{commit}^", commit, "--", str(FRAGMENTS),
    )
    return {
        path for path in map(Path, filter(None, deleted.split("\0")))
        if path.parent == FRAGMENTS and path.suffix == ".md" and path.name != "README.md"
    }


def reviewed_release_head(repository, branch, commit):
    pages = json.loads(output(
        "gh", "api", "--paginate", "--slurp",
        f"repos/{repository}/commits/{commit}/pulls?per_page=100",
    ))
    for page in pages:
        for pr in page:
            head = pr["head"]
            base = pr["base"]
            if (
                pr["merged_at"]
                and pr["merge_commit_sha"] == commit
                and base["ref"] == branch
                and (base["repo"] or {}).get("full_name") == repository
                and head["ref"] == "automation/release"
                and (head["repo"] or {}).get("full_name") == repository
            ):
                return head["sha"]
    return None


def publish_release(changelogs, target, reviewed, fragments):
    parent = f"{target}^"
    reviewed_parent = f"{reviewed}^"
    reviewed_tree = f"{reviewed}^{{tree}}"
    available = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", reviewed_parent],
        stdout=subprocess.DEVNULL,
    )
    if available.returncode != 0:
        subprocess.run(["git", "fetch", "--no-tags", "--depth=2", "origin", reviewed], check=True)

    if (
        not fragments
        or fragments != deleted_fragments(reviewed)
        or output(
            "git", "--literal-pathspecs", "diff", "--name-only", reviewed_parent, parent,
            "--", *sorted(map(str, fragments)),
        )
        or output("git", "rev-parse", f"{target}^{{tree}}") != output("git", "rev-parse", reviewed_tree)
    ):
        raise SystemExit(
            "The merged files or deleted fragments differ from the reviewed release PR. "
            "Revert the release PR on the release branch to restore its fragments, "
            "then merge the newly generated release PR."
        )

    components = set()
    for path in sorted(fragments):
        content = output("git", "show", f"{parent}:{path}")
        affected, _ = parse_fragment(path, content, changelogs)
        components.update(affected)

    tags = []
    for component in sorted(components):
        path = changelogs[component]
        previous = ""
        if output("git", "ls-tree", parent, "--", str(path)):
            previous = output("git", "show", f"{parent}:{path}")
        current = output("git", "show", f"{target}:{path}")
        versions = set(RELEASE_HEADING.findall(current))
        added = versions - set(RELEASE_HEADING.findall(previous))
        if len(added) != 1:
            raise SystemExit(f"{path}: expected exactly one new version heading.")
        version, = added
        tags.append(f"{component}/v{version}")

    if tags:
        refs = [f"{target}:refs/tags/{tag}" for tag in tags]
        subprocess.run(["git", "push", "--atomic", "origin", *refs], check=True)
        print(f"Released at {target}: {', '.join(tags)}")


def next_version(component, release_date, history):
    year = release_date.strftime("%y")
    month = release_date.month
    prefix = f"{component}/v"
    previous = [
        tag.removeprefix(prefix)
        for tag in output("git", "tag", "--list", f"{prefix}{year}.{month}.*").splitlines()
    ]
    # A release PR may already be merged while its tag workflow is still running.
    previous.extend(
        version for version in RELEASE_HEADING.findall(history)
        if version.startswith(f"{year}.{month}.")
    )
    sequences = (
        int(version.rsplit(".", 1)[1])
        for version in previous
        if re.fullmatch(VERSION, version)
    )
    sequence = max(sequences, default=-1)
    return f"{year}.{month}.{sequence + 1}"


def load_changelogs(value):
    try:
        components = json.loads(value)
    except json.JSONDecodeError as error:
        raise SystemExit(f"Invalid components input: {error}") from None
    if not isinstance(components, dict) or not components:
        raise SystemExit("The components input must be a non-empty JSON object.")

    changelogs = {}
    root = Path.cwd()
    seen = set()
    for component, filename in components.items():
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", component):
            raise SystemExit(f"Invalid component tag prefix: {component}")
        if not isinstance(filename, str):
            raise SystemExit(f"{component}: expected a changelog path.")
        path = Path(filename)
        if (
            path.is_absolute()
            or ".." in path.parts
            or ".git" in path.parts
            or FRAGMENTS in path.parents
            or path.suffix != ".md"
            or not path.resolve().is_relative_to(root)
            or path.resolve() in seen
        ):
            raise SystemExit(f"{component}: expected a unique repository-relative Markdown path.")
        seen.add(path.resolve())
        changelogs[component] = path

    return changelogs


def parse_fragment(path, content, changelogs):
    header, _, body = content.partition("\n")
    prefix, _, names = header.partition(":")
    components = set(names.split())
    if prefix != "Components" or not components or not body.strip():
        raise SystemExit(f"{path}: expected 'Components: <names>' and release notes.")
    if unknown := components - changelogs.keys():
        raise SystemExit(f"{path}: unknown components: {', '.join(sorted(unknown))}")
    return components, body.strip()


def changelog_sections(content, component):
    header = []
    if front_matter := FRONT_MATTER.match(content):
        header.append(front_matter[0].rstrip("\n"))
        content = content[front_matter.end():].lstrip("\n")

    title, _, history = content.partition("\n")
    if title.startswith("# "):
        return [*header, title], history

    return [*header, f"# `{component}` changelog"], content


def read_changelog(path):
    if path.exists():
        return path.read_text(encoding="utf-8")
    return ""



def output(*args):
    return subprocess.check_output(args, text=True)


if __name__ == "__main__":
    main()
