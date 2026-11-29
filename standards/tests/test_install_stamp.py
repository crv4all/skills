"""``install.sh`` records the release tag the source checkout is at in the stamp."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

INSTALL = Path(__file__).resolve().parents[2] / "install.sh"


def git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(root), "-c", "user.email=a@b.c", "-c", "user.name=n", *args],
        check=True,
        capture_output=True,
    )


@pytest.fixture
def source(tmp_path: Path) -> Path:
    root = tmp_path / "src"
    skill = root / "skills" / "processes" / "crv-demo"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("---\nname: crv-demo\n---\n# Demo\n", encoding="utf-8")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "x")
    return root


def stamp_of(source: Path, tmp_path: Path) -> dict[str, str]:
    dest = tmp_path / "out"
    done = subprocess.run(
        ["sh", str(INSTALL), "--all", "--source", str(source), "--dir", str(dest), "--quiet"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    lines = (dest / "crv-demo" / ".crv-install").read_text(encoding="utf-8").splitlines()
    return dict(line.split("=", 1) for line in lines if "=" in line and not line.startswith("#"))


def test_a_checkout_at_a_release_records_it(source: Path, tmp_path: Path) -> None:
    git(source, "tag", "v0.2.0")
    git(source, "tag", "v0.10.0")
    git(source, "tag", "aidlc-pilot-1")
    stamp = stamp_of(source, tmp_path)
    assert stamp["version"] == "v0.10.0"  # the newest by number, not by text
    assert stamp["commit"]


def test_a_checkout_that_is_not_at_a_release_leaves_the_version_empty(
    source: Path, tmp_path: Path
) -> None:
    git(source, "tag", "aidlc-pilot-1")
    assert stamp_of(source, tmp_path)["version"] == ""
