"""``next`` tells a session to plan a Slice that is still in planning, and when it is due.

The rule: a Slice is planned (Inception increment), built, built and tested, then released.
Planning of a Slice is due when the Slice before it, in execution order, reaches Build and
Test. Planning earlier is never refused; ``next`` and ``status`` say it is not due yet.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from test_aidlc_slices import put, two_slices
from test_aidlc_state import Bolt, open_bolt, skip_inception, skip_unit_stages


@pytest.fixture
def bolt(tmp_path: Path) -> Bolt:
    done = open_bolt(tmp_path)
    assert done.returncode == 0, done.stderr
    return Bolt(tmp_path, Path(json.loads(done.stdout)["bolt"]))


def three_slices(p: Bolt) -> None:
    skip_inception(p)
    code, data, _ = put(
        p,
        {
            "slices": [{"id": "s1"}, {"id": "s2"}, {"id": "s3"}],
            "units": [
                {"id": "u1", "slice": "s1"},
                {"id": "u2", "slice": "s2"},
                {"id": "u3", "slice": "s3"},
            ],
        },
    )
    assert code == 0, data


def build(p: Bolt, sid: str, unit: str) -> None:
    assert p.run("slice", "--ready", sid)[0] == 0
    skip_unit_stages(p, unit)


def nxt(p: Bolt, sid: str) -> dict[str, Any]:
    code, data, _ = p.run("next", "--slice", sid)
    assert code == 0
    return data


def line(p: Bolt, sid: str) -> str:
    text = p.run("status", "--format", "text")[2]
    return next(row for row in text.splitlines() if row.strip().startswith(f"slice {sid} "))


def test_a_planning_slice_routes_to_inception_not_build_and_test(bolt: Bolt) -> None:
    three_slices(bolt)
    data = nxt(bolt, "s3")
    assert data["action"] == "plan-slice" and data["slice"] == "s3"
    assert data["skill"] == "crv-aidlc-inception"
    assert data["reference"] == "SKILL.md#later-slices"
    assert data["stage"] is None and data["blocked_by"] == []


def test_planning_before_the_previous_slice_is_built_is_shown_not_due(bolt: Bolt) -> None:
    three_slices(bolt)
    data = nxt(bolt, "s3")
    assert data["due"] is False
    assert data["wait"] == "planning is due when slice s2 reaches Build and Test"
    assert "blocked" not in data  # report only: nothing is refused


def test_planning_is_due_when_the_previous_slice_is_built(bolt: Bolt) -> None:
    three_slices(bolt)
    build(bolt, "s1", "u1")
    build(bolt, "s2", "u2")
    assert nxt(bolt, "s2")["action"] != "plan-slice"
    data = nxt(bolt, "s3")
    assert data["due"] is True and "wait" not in data
    assert "plan now" in line(bolt, "s3")


def test_the_first_slice_has_no_wait(bolt: Bolt) -> None:
    three_slices(bolt)
    data = nxt(bolt, "s1")
    assert data["action"] == "plan-slice" and data["due"] is True and "wait" not in data


def test_a_cancelled_slice_is_skipped_when_finding_the_previous_one(bolt: Bolt) -> None:
    three_slices(bolt)
    build(bolt, "s1", "u1")
    assert bolt.run("units", "--cancel", "u2", "--reason", "dropped")[0] == 0
    data = nxt(bolt, "s3")  # s2 is cancelled, so s1 is the Slice before s3
    assert data["due"] is True
    assert nxt(bolt, "s2")["action"] == "none"


def test_status_words_a_planning_slice(bolt: Bolt) -> None:
    three_slices(bolt)
    assert "plan when s2 reaches Build and Test" in line(bolt, "s3")
    assert "plan now" in line(bolt, "s1")
    build(bolt, "s1", "u1")
    assert "plan now" in line(bolt, "s2")
    assert "plan when s2 reaches Build and Test" in line(bolt, "s3")


def test_bolt_next_names_the_due_slice_beside_the_current_work(bolt: Bolt) -> None:
    three_slices(bolt)
    assert "plan_next" not in bolt.run("next")[1]  # s1 is not a later Slice; s2 is not due
    build(bolt, "s1", "u1")
    assert bolt.run("next")[1]["plan_next"]["slice"] == "s2"
    build(bolt, "s2", "u2")
    data = bolt.run("next")[1]
    assert data["plan_next"]["slice"] == "s3"
    assert data["plan_next"]["message"] == "plan slice s3 next"
    assert data["stage"] or data["action"] == "units"  # the current work is still there


def test_a_ready_slice_routes_as_before(bolt: Bolt) -> None:
    skip_inception(bolt)
    two_slices(bolt)
    assert bolt.run("jira", "--off", "--reason", "t")[0] == 0
    assert bolt.run("slice", "--ready", "s1")[0] == 0
    data = nxt(bolt, "s1")
    assert data["stage"] == "build-and-test" and data["action"] != "plan-slice"
    assert data["blocked"] == "units not finished: u1, u2"
