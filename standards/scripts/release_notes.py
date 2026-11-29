#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Decide whether main needs a release, and write the release notes.

The release workflow runs this after CI passes on main. The version lives in
``pyproject.toml``; the notes are the matching ``## [<version>]`` section of
``CHANGELOG.md``. A release is cut when the tag ``v<version>`` does not exist
yet, so merging a pull request that bumps the version is the whole trigger and
every other merge is a no-op.

Exit codes follow ``lib.cli``: 0 means the decision was made (release or not),
1 means a release is due but the changelog has no usable section for it, so the
workflow fails loudly instead of tagging without notes.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import cli, log

LOGGER = log.get_logger("release-notes")

_VERSION = re.compile(r"^\d+\.\d+\.\d+$")
_PROJECT_VERSION = re.compile(r'^version\s*=\s*"([^"]+)"\s*$', re.MULTILINE)
_LINK_DEFINITION = re.compile(r"^\[[^\]]+\]:\s+\S+")


class ReleaseError(Exception):
    """The repository state does not allow a release; the message says why."""


def read_version(pyproject: str) -> str:
    """The ``[project]`` version, which must be plain ``x.y.z``."""
    project = re.search(r"^\[project\]\s*$(.*?)(?=^\[|\Z)", pyproject, re.MULTILINE | re.DOTALL)
    found = _PROJECT_VERSION.search(project.group(1)) if project else None
    if not found:
        raise ReleaseError("pyproject.toml has no [project] version")
    version = found.group(1)
    if not _VERSION.match(version):
        raise ReleaseError(f"version {version!r} is not x.y.z")
    return version


def extract_notes(changelog: str, version: str) -> str:
    """The body of ``## [<version>]``, up to the next release heading or link list."""
    heading = re.compile(rf"^## \[{re.escape(version)}\](\s.*)?$")
    lines = changelog.splitlines()
    start = next((i for i, line in enumerate(lines) if heading.match(line)), None)
    if start is None:
        raise ReleaseError(f"CHANGELOG.md has no '## [{version}]' section")
    body: list[str] = []
    for line in lines[start + 1 :]:
        if line.startswith("## ") or _LINK_DEFINITION.match(line):
            break
        body.append(line)
    notes = "\n".join(body).strip()
    if not notes:
        raise ReleaseError(f"the '## [{version}]' section of CHANGELOG.md is empty")
    return notes + "\n"


def plan(pyproject: str, changelog: str, existing_tags: set[str]) -> dict[str, object]:
    """The decision. Raises ReleaseError when a release is due but cannot be made."""
    version = read_version(pyproject)
    tag = f"v{version}"
    if tag in existing_tags:
        return {"release": False, "version": version, "tag": tag, "reason": "tag exists"}
    notes = extract_notes(changelog, version)
    return {
        "release": True,
        "version": version,
        "tag": tag,
        "reason": "new version",
        "notes": notes,
    }


def git_tags(root: Path) -> set[str]:
    done = subprocess.run(
        ["git", "-C", str(root), "tag", "--list"], capture_output=True, text=True, check=False
    )
    if done.returncode != 0:
        raise ReleaseError(f"git tag --list failed: {done.stderr.strip()}")
    return set(done.stdout.split())


def write_github_output(decision: dict[str, object], path: Optional[str]) -> None:
    if not path:
        return
    with Path(path).open("a", encoding="utf-8") as handle:
        for key in ("release", "version", "tag"):
            value = decision[key]
            handle.write(f"{key}={str(value).lower() if isinstance(value, bool) else value}\n")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Decide whether main needs a release and write its notes.",
        epilog=cli.EXIT_CODE_HELP,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--root", default=".", help="repository root (default: .)")
    parser.add_argument("--notes-file", help="write the release notes here when a release is due")
    parser.add_argument(
        "--github-output",
        action="store_true",
        help="append release, version and tag to $GITHUB_OUTPUT",
    )
    parser.add_argument("-v", "--verbose", action="store_true")
    parser.add_argument("-q", "--quiet", action="store_true")
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    log.configure(verbose=args.verbose, quiet=args.quiet)
    root = Path(args.root)
    try:
        pyproject = (root / "pyproject.toml").read_text(encoding="utf-8")
        changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    except OSError as exc:
        LOGGER.error("cannot read %s", exc.filename)
        return cli.EXIT_INPUT
    try:
        decision = plan(pyproject, changelog, git_tags(root))
    except ReleaseError as exc:
        LOGGER.error("%s", exc)
        cli.emit({"release": False, "error": str(exc)})
        return cli.EXIT_FINDINGS
    notes = decision.pop("notes", None)
    if notes and args.notes_file:
        Path(args.notes_file).write_text(str(notes), encoding="utf-8")
    LOGGER.info("%s: %s", decision["tag"], decision["reason"])
    if args.github_output:
        write_github_output(decision, os.environ.get("GITHUB_OUTPUT"))
    cli.emit(decision)
    return cli.EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
