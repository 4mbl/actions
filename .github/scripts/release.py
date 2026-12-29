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
COMPONENTS = {
    "changeset-comment",
    "changeset-pr-comment",
    "ci-bun-bun",
    "ci-node-pnpm",
    "ci-python-uv",
}
VERSION = r"[0-9]{2}\.(?:[1-9]|1[0-2])\.(?:0|[1-9][0-9]*)"
RELEASE_PATH = re.compile(rf"\.releases/([^/]+)/(v{VERSION})\.md")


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
        path for path in Path(".changelog-fragments").glob("*.md") if path.name != "README.md"
    )
    if not fragments:
        print("No pending fragments.")
        return

    notes = {}
    for path in fragments:
        header, _, body = path.read_text(encoding="utf-8").partition("\n")
        prefix, _, names = header.partition(":")
        components = set(names.split())
        if prefix != "Components" or not components or not body.strip():
            raise SystemExit(f"{path}: expected 'Components: <names>' and release notes.")
        if unknown := components - COMPONENTS:
            raise SystemExit(f"{path}: unknown components: {', '.join(sorted(unknown))}")
        first, *continuation = body.strip().splitlines()
        indented = [f"  {line}" if line else "" for line in continuation]
        entry = "\n".join([f"- {first}", *indented])
        for component in components:
            notes.setdefault(component, []).append(entry)

    release_date = datetime.now(timezone.utc).date()
    releases = {}
    for component, entries in sorted(notes.items()):
        version = next_version(component, release_date)
        tag = f"{component}/v{version}"
        path = Path(f".releases/{tag}.md")
        releases[path] = f"# {tag}\n\n" + "\n\n".join(entries) + "\n"

    for path, content in releases.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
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

    repository = os.environ["GITHUB_REPOSITORY"]
    pages = json.loads(output(
        "gh", "api", "--paginate", "--slurp",
        f"repos/{repository}/pulls/{pr['number']}/files?per_page=100",
    ))
    tags = []
    for page in pages:
        for file in page:
            filename = file["filename"]
            if file["status"] != "added" or not filename.startswith(".releases/"):
                continue
            match = RELEASE_PATH.fullmatch(filename)
            if not match or match[1] not in COMPONENTS or not Path(filename).is_file():
                raise SystemExit(f"Invalid release record: {filename}")
            tags.append(f"{match[1]}/{match[2]}")

    if tags:
        refs = [f"{target}:refs/tags/{tag}" for tag in tags]
        subprocess.run(["git", "push", "--atomic", "origin", *refs], check=True)
        print(f"Released at {target}: {', '.join(tags)}")


def next_version(component, release_date):
    year = release_date.strftime("%y")
    month = release_date.month
    prefix = f"{component}/v"
    previous = [
        tag.removeprefix(prefix)
        for tag in output("git", "tag", "--list", f"{prefix}{year}.{month}.*").splitlines()
    ]
    # A release PR may already be merged while its tag workflow is still running.
    previous.extend(
        path.stem.removeprefix("v")
        for path in Path(".releases", component).glob(f"v{year}.{month}.*.md")
    )
    sequences = (
        int(version.rsplit(".", 1)[1])
        for version in previous
        if re.fullmatch(VERSION, version)
    )
    sequence = max(sequences, default=-1)
    return f"{year}.{month}.{sequence + 1}"


def output(*args):
    return subprocess.check_output(args, text=True)


if __name__ == "__main__":
    main()
