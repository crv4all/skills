"""``lint_story.py`` holds a Jira Story description to the story standard.

A description that reached Jira thin, off-template or full of ids nobody outside
the planning can read is expensive to repair, so the check runs before a create or
an edit and again on the read-back. These tests pin what it catches and what it
must let through.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "skills" / "processes" / "crv-create-jira-story" / "scripts" / "lint_story.py"

CONTEXT = (
    "The curated layer has no table for resolved claims today, so every report rebuilds them "
    "from raw events and the numbers differ between teams. The resolver keeps every override "
    "in an append-only ledger, so a correction never deletes history, and the two source "
    "systems agree on the animal key already. This story builds the first model of that "
    "layer and unblocks the reports that wait for a single agreed table of resolved claims."
)

GOOD = f"""Resolved claims exist as one curated table, so every report reads the same numbers.

## Context

{CONTEXT}

## Scope

- `claims_resolved` model in the curated schema
- A seed with the override reasons

## Acceptance criteria

- [ ] `claims_resolved` has one row per claim and a unique test on its key
- [ ] The data owner signs off the override reasons

## Test plan

- Data test: unique and not null on the claim key
- Sign-off: the data owner approves the seed

## Dependencies

Blocked by ABC-14: the raw events must be loaded first.

## Technical notes

- Repository `warehouse-dbt`, folder `models/curated/`

## References

- Unit write-up: https://example.test/unit
- Decision: the claim resolver keeps an override ledger (D101): https://example.test/d101
- Plan u15
"""


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], capture_output=True, text=True, timeout=60
    )


def lint(tmp_path: Path, text: str, *flags: str) -> tuple[int, list[dict]]:
    path = tmp_path / "story.md"
    path.write_text(text, encoding="utf-8")
    result = run(*flags, str(path))
    return result.returncode, json.loads(result.stdout)["results"][0]["findings"]


def rules(findings: list[dict]) -> set[str]:
    return {f["rule"] for f in findings}


def test_a_good_story_passes_both_profiles(tmp_path: Path) -> None:
    for profile in ("default", "aidlc"):
        code, findings = lint(tmp_path, GOOD, "--profile", profile)
        assert (code, findings) == (0, [])


def test_missing_required_sections_are_findings(tmp_path: Path) -> None:
    text = GOOD.replace("## Test plan", "## Checks")
    code, findings = lint(tmp_path, text, "--profile", "default")
    assert code == 1
    assert "missing-section" in rules(findings)


def test_the_default_profile_does_not_need_aidlc_sections(tmp_path: Path) -> None:
    text = (
        "Expired tokens are rejected at ingest, so a revoked client stops writing at once.\n\n"
        "## Acceptance criteria\n\n- [ ] A request with an expired token returns 401\n\n"
        "## Test plan\n\n- Integration: post an expired token and assert 401\n\n"
        "## Dependencies\n\nNone\n"
    )
    assert lint(tmp_path, text, "--profile", "default") == (0, [])
    code, findings = lint(tmp_path, text, "--profile", "aidlc")
    assert code == 1
    assert {f["detail"] for f in findings} >= {"required section '## Context' is missing"}


def test_a_thin_context_fails_under_aidlc_only(tmp_path: Path) -> None:
    text = GOOD.replace(CONTEXT, "Short context.")
    code, findings = lint(tmp_path, text, "--profile", "aidlc")
    assert code == 1
    assert "context-too-thin" in rules(findings)
    assert lint(tmp_path, text, "--profile", "default") == (0, [])


def test_planning_ids_outside_references_are_findings(tmp_path: Path) -> None:
    text = GOOD.replace("one row per claim", "one row per claim (D101, contract 6, u15)")
    code, findings = lint(tmp_path, text, "--profile", "aidlc")
    assert code == 1
    ids = [f["detail"] for f in findings if f["rule"] == "planning-id"]
    assert any("D101" in d for d in ids)
    assert any("contract 6" in d for d in ids)
    assert any("u15" in d for d in ids)


def test_planning_ids_inside_references_are_allowed(tmp_path: Path) -> None:
    assert "D101" in GOOD.split("## References")[1]
    assert lint(tmp_path, GOOD, "--profile", "aidlc") == (0, [])


def test_jira_keys_are_not_planning_ids(tmp_path: Path) -> None:
    code, findings = lint(tmp_path, GOOD, "--profile", "aidlc")
    assert "ABC-14" in GOOD
    assert (code, findings) == (0, [])


def test_an_unknown_heading_fails_under_aidlc_only(tmp_path: Path) -> None:
    text = GOOD.replace("## Technical notes", "## Notes")
    code, findings = lint(tmp_path, text, "--profile", "aidlc")
    assert code == 1
    assert {"heading", "missing-section"} <= rules(findings)
    assert lint(tmp_path, text, "--profile", "default")[0] == 0


def test_jira_escaped_checkboxes_are_accepted(tmp_path: Path) -> None:
    text = GOOD.replace("- [ ] ", "* \\[ \\] ")
    assert lint(tmp_path, text, "--profile", "aidlc") == (0, [])


def test_fenced_code_is_ignored(tmp_path: Path) -> None:
    text = GOOD.replace(
        "- Repository `warehouse-dbt`, folder `models/curated/`",
        "- Sample:\n\n```sql\n-- D101 and u15 -> contract 6\nselect 1\n```",
    )
    assert lint(tmp_path, text, "--profile", "aidlc") == (0, [])


def test_html_comments_are_ignored(tmp_path: Path) -> None:
    text = GOOD + (
        "\n<!-- aidlc-refs:begin (generated by aidlc_refs.py link; do not edit) -->\n"
        "<!-- aidlc-refs:end -->\n"
    )
    assert lint(tmp_path, text, "--profile", "aidlc") == (0, [])


def test_an_arrow_next_to_a_comment_is_still_a_finding(tmp_path: Path) -> None:
    text = GOOD.replace("one row per claim", "one row per claim -> per animal <!-- note -->")
    code, findings = lint(tmp_path, text, "--profile", "aidlc")
    assert code == 1
    assert "arrow" in rules(findings)


def test_dashes_and_placeholders_are_findings(tmp_path: Path) -> None:
    text = GOOD.replace("one row per claim", "one row per claim — TBD")
    code, findings = lint(tmp_path, text, "--profile", "default")
    assert code == 1
    assert {"placeholder", "em or en dash"} <= rules(findings)


def test_dep_placeholders_need_the_flag(tmp_path: Path) -> None:
    text = GOOD.replace("ABC-14", "[[dep:2]]")
    assert lint(tmp_path, text, "--profile", "aidlc")[0] == 1
    assert lint(tmp_path, text, "--profile", "aidlc", "--allow-dep-placeholders") == (0, [])


def test_references_need_plain_labels(tmp_path: Path) -> None:
    text = GOOD.replace("- Unit write-up: https://example.test/unit", "- https://example.test/unit")
    code, findings = lint(tmp_path, text, "--profile", "aidlc")
    assert code == 1
    assert "reference-label" in rules(findings)


def test_json_mode_reports_per_key(tmp_path: Path) -> None:
    path = tmp_path / "stored.json"
    path.write_text(json.dumps({"ABC-1": GOOD, "ABC-2": "Thin."}), encoding="utf-8")
    result = run("--profile", "aidlc", "--json", str(path))
    assert result.returncode == 1
    payload = json.loads(result.stdout)
    by_key = {r["source"]: r["findings"] for r in payload["results"]}
    assert by_key["ABC-1"] == []
    assert by_key["ABC-2"]
    assert payload["ok"] is False


def test_exit_codes_for_usage_and_missing_files(tmp_path: Path) -> None:
    assert run().returncode == 2
    assert run(str(tmp_path / "absent.md")).returncode == 3
    bad = tmp_path / "bad.json"
    bad.write_text("{", encoding="utf-8")
    assert run("--json", str(bad)).returncode == 2


@pytest.mark.parametrize("flag", ["--help"])
def test_help_runs_on_the_stock_interpreter(flag: str) -> None:
    assert run(flag).returncode == 0
