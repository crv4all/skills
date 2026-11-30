"""The release script decides from pyproject, the changelog and the existing tags."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from release_notes import ReleaseError, extract_notes, plan, read_version

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "release_notes.py"

PYPROJECT = '[project]\nname = "x"\nversion = "0.2.0"\n\n[tool.other]\nversion = "9.9.9"\n'
CHANGELOG = """# Changelog

## [Unreleased]

### Added

- Not released yet.

## [0.2.0] — 2026-11-29

### Changed

- Two.

## [0.1.0] — 2026-08-18

- One.

[Unreleased]: https://example.test/compare/v0.2.0...HEAD
[0.2.0]: https://example.test/releases/tag/v0.2.0
"""


def test_the_project_version_is_read_not_another_tables() -> None:
    assert read_version(PYPROJECT) == "0.2.0"


@pytest.mark.parametrize("text", ['[tool.x]\nversion = "1.0.0"\n', '[project]\nversion = "1.0"\n'])
def test_a_missing_or_malformed_version_is_refused(text: str) -> None:
    with pytest.raises(ReleaseError):
        read_version(text)


def test_notes_are_the_versions_own_section_only() -> None:
    notes = extract_notes(CHANGELOG, "0.2.0")
    assert notes == "### Changed\n\n- Two.\n"


def test_the_last_section_does_not_swallow_the_link_list() -> None:
    notes = extract_notes(CHANGELOG, "0.1.0")
    assert notes == "- One.\n"


def test_a_missing_section_fails_clearly() -> None:
    with pytest.raises(ReleaseError, match=r"no '## \[0.3.0\]' section"):
        extract_notes(CHANGELOG, "0.3.0")


def test_an_empty_section_fails() -> None:
    with pytest.raises(ReleaseError, match="empty"):
        extract_notes("## [0.2.0] — 2026-11-29\n\n## [0.1.0]\n- x\n", "0.2.0")


def test_an_existing_tag_means_nothing_to_do() -> None:
    decision = plan(PYPROJECT, CHANGELOG, {"v0.2.0", "aidlc-pilot-1"})
    assert decision["release"] is False and decision["tag"] == "v0.2.0"


def test_a_new_version_is_released_with_its_notes() -> None:
    decision = plan(PYPROJECT, CHANGELOG, {"v0.1.0"})
    assert decision["release"] is True and decision["notes"] == "### Changed\n\n- Two.\n"


def test_a_new_version_without_a_changelog_section_fails_even_if_other_tags_exist() -> None:
    with pytest.raises(ReleaseError):
        plan(PYPROJECT.replace("0.2.0", "0.3.0"), CHANGELOG, {"v0.2.0"})


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def test_the_script_reads_tags_and_writes_notes(run_script, tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    (tmp_path / "CHANGELOG.md").write_text(CHANGELOG, encoding="utf-8")
    git(tmp_path, "init", "-q")
    git(
        tmp_path,
        "-c",
        "user.email=a@b.c",
        "-c",
        "user.name=n",
        "commit",
        "-q",
        "--allow-empty",
        "-m",
        "x",
    )
    notes = tmp_path / "notes.md"
    result = run_script(SCRIPT, ["--root", str(tmp_path), "--notes-file", str(notes), "-q"])
    assert result.returncode == 0 and result.json["release"] is True
    assert notes.read_text(encoding="utf-8") == "### Changed\n\n- Two.\n"
    git(tmp_path, "tag", "v0.2.0")
    again = run_script(SCRIPT, ["--root", str(tmp_path), "-q"])
    assert again.returncode == 0 and again.json["release"] is False


def test_the_script_exits_1_when_the_section_is_missing(run_script, tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    (tmp_path / "CHANGELOG.md").write_text("## [Unreleased]\n", encoding="utf-8")
    git(tmp_path, "init", "-q")
    result = run_script(SCRIPT, ["--root", str(tmp_path), "-q"])
    assert result.returncode == 1
