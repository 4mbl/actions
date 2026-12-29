#!/usr/bin/env python3
"""Prepare component release notes and tag merged release PRs."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
FRAGMENTS = Path(".changelog-fragments")
CHANGELOGS = {
    "changeset-comment": Path("changelogs/changeset-comment.md"),
    "changeset-pr-comment": Path("changeset/pr-comment/CHANGELOG.md"),
    "ci-bun-bun": Path("changelogs/ci-bun-bun.md"),
    "ci-node-pnpm": Path("changelogs/ci-node-pnpm.md"),
    "ci-python-uv": Path("changelogs/ci-python-uv.md"),
}
VERSION = r"[0-9]{2}\.(?:[1-9]|1[0-2])\.(?:0|[1-9][0-9]*)"
RELEASE_HEADING = re.compile(rf"^## v({VERSION})$", re.MULTILINE)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prepare")
    commands.add_parser("publish")
    args = parser.parse_args()
    os.chdir(ROOT)

    if args.command == "prepare":
        prepare()
    else:
        publish()


def prepare():
    fragments = sorted(
        path for path in FRAGMENTS.glob("*.md") if path.name != "README.md"
    )
    if not fragments:
        print("No pending fragments.")
        return

    notes = {}
    for path in fragments:
        components, body = parse_fragment(path, path.read_text(encoding="utf-8"))
        first, *continuation = body.splitlines()
        indented = [f"  {line}" if line else "" for line in continuation]
        entry = "\n".join([f"- {first}", *indented])
        for component in components:
            notes.setdefault(component, []).append(entry)

    release_date = datetime.now(timezone.utc).date()
    for component, entries in sorted(notes.items()):
        path = CHANGELOGS[component]
        title, _, history = read_changelog(path).partition("\n")
        version = next_version(component, release_date, history)
        release = f"## v{version}\n\n" + "\n\n".join(entries)
        sections = [title, release]
        if history := history.strip():
            sections.append(history)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n\n".join(sections) + "\n", encoding="utf-8")
        print(path)

    for path in fragments:
        path.unlink()


def publish():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    pr = event["pull_request"]
    if not pr["merged"] or pr["base"]["ref"] != "main":
        raise SystemExit("Publishing requires a merged PR targeting main.")

    target = pr["merge_commit_sha"]
    if target != output("git", "rev-parse", "HEAD").strip():
        raise SystemExit("Checkout must match the release PR merge commit.")

    parent = f"{target}^"
    deleted = output(
        "git", "diff", "--no-renames", "--diff-filter=D", "--name-only", "-z",
        parent, target, "--", str(FRAGMENTS),
    )
    components = set()
    for filename in filter(None, deleted.split("\0")):
        path = Path(filename)
        if path.parent != FRAGMENTS or path.suffix != ".md" or path.name == "README.md":
            continue
        affected, _ = parse_fragment(path, output("git", "show", f"{parent}:{filename}"))
        components.update(affected)

    tags = []
    for component in sorted(components):
        path = CHANGELOGS[component]
        previous = ""
        if output("git", "ls-tree", parent, "--", str(path)):
            previous = output("git", "show", f"{parent}:{path}")
        versions = set(RELEASE_HEADING.findall(read_changelog(path)))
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


def parse_fragment(path, content):
    header, _, body = content.partition("\n")
    prefix, _, names = header.partition(":")
    components = set(names.split())
    if prefix != "Components" or not components or not body.strip():
        raise SystemExit(f"{path}: expected 'Components: <names>' and release notes.")
    if unknown := components - CHANGELOGS.keys():
        raise SystemExit(f"{path}: unknown components: {', '.join(sorted(unknown))}")
    return components, body.strip()


def read_changelog(path):
    if path.exists():
        return path.read_text(encoding="utf-8")
    return "# Changelog"



def output(*args):
    return subprocess.check_output(args, text=True)


if __name__ == "__main__":
    main()
