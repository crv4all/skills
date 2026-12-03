"""A Bolt has one wrapper Epic and every Slice an Epic of its own, with a Story per Unit.

With Jira on and more than one live Slice, a Slice is not ready until its Epic and its
Units' Stories are recorded, Construction of a Unit needs its Slice's Epic, and status
says what filing lacks. A single-Slice Bolt needs only the Bolt's Epic.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from test_aidlc_slices import put, two_slices
from test_aidlc_state import Bolt, open_bolt, skip_inception

STAGE = ("--stage", "functional-design")
DECIDE = ("decide", *STAGE, "--decision", "skip", "--reason", "t")


@pytest.fixture
def bolt(tmp_path: Path) -> Bolt:
    done = open_bolt(tmp_path)
    assert done.returncode == 0, done.stderr
    return Bolt(tmp_path, Path(json.loads(done.stdout)["bolt"]))


def planned(p: Bolt) -> None:
    skip_inception(p)
    two_slices(p)
    assert p.run("jira", "--on")[0] == 0  # the test Bolt opens with Jira off


def codes(data: dict) -> set[str]:
    return {f["code"] for f in data.get("findings", [])}


def stories(p: Bolt, *pairs: str) -> None:
    for pair in pairs:
        unit, key = pair.split("=")
        assert p.run("jira", "--unit", unit, "--story", key)[0] == 0


def test_ready_is_refused_without_the_slice_epic_and_stories(bolt: Bolt) -> None:
    planned(bolt)
    code, data, err = bolt.run("slice", "--ready", "s1")
    assert code == 1 and codes(data) == {"jira-filing-missing"}
    assert "its Epic and Stories for u1, u2" in err
    assert "jira-handoff.md" in data["findings"][0]["message"]
    assert bolt.run("jira", "--slice", "s1", "--epic", "DAP-11")[0] == 0
    code, data, err = bolt.run("slice", "--ready", "s1")
    assert code == 1 and "is missing Stories for u1, u2." in err
    stories(bolt, "u1=DAP-12", "u2=DAP-13")
    assert bolt.run("slice", "--ready", "s1")[0] == 0


def test_ready_needs_only_the_stories_of_its_own_slice(bolt: Bolt) -> None:
    planned(bolt)
    bolt.run("jira", "--slice", "s1", "--epic", "DAP-11")
    stories(bolt, "u1=DAP-12", "u2=DAP-13")
    assert bolt.run("slice", "--ready", "s1")[0] == 0
    code, _, err = bolt.run("slice", "--ready", "s2")
    assert code == 1 and "its Epic and Stories for u3" in err


def test_jira_off_and_single_slice_bolts_need_no_slice_epic(bolt: Bolt) -> None:
    planned(bolt)
    assert bolt.run("jira", "--off", "--reason", "no Jira here")[0] == 0
    assert bolt.run("slice", "--ready", "s1")[0] == 0


def test_a_single_slice_bolt_needs_no_slice_epic(bolt: Bolt) -> None:
    skip_inception(bolt)
    put(bolt, {"slices": [{"id": "s1"}], "units": [{"id": "u1", "slice": "s1"}]})
    assert bolt.run("jira", "--epic", "DAP-1")[0] == 0
    assert bolt.run("slice", "--ready", "s1")[0] == 0
    assert bolt.run(*DECIDE, "--unit", "u1")[0] == 1  # the Story check stays
    stories(bolt, "u1=DAP-2")
    assert bolt.run(*DECIDE, "--unit", "u1")[0] == 0


def test_construction_is_refused_while_the_units_slice_has_no_epic(bolt: Bolt) -> None:
    planned(bolt)
    assert bolt.run("jira", "--off", "--reason", "x")[0] == 0
    assert bolt.run("slice", "--ready", "s1")[0] == 0
    assert bolt.run("jira", "--on")[0] == 0
    stories(bolt, "u1=DAP-12")
    code, data, _ = bolt.run(*DECIDE, "--unit", "u1")
    assert code == 1 and codes(data) == {"jira-slice-epic-missing"}
    assert "jira --bolt <p> --slice s1 --epic KEY" in data["findings"][0]["message"]
    assert bolt.run("jira", "--slice", "s1", "--epic", "DAP-11")[0] == 0
    assert bolt.run(*DECIDE, "--unit", "u1")[0] == 0
    code, data, _ = bolt.run(*DECIDE, "--unit", "u2")
    assert code == 1 and codes(data) == {"jira-story-missing"}  # the Story check stays


def test_status_and_next_name_what_filing_lacks_for_a_ready_slice(bolt: Bolt) -> None:
    planned(bolt)
    bolt.run("jira", "--off", "--reason", "x")
    assert bolt.run("slice", "--ready", "s1")[0] == 0
    bolt.run("jira", "--on")
    text = bolt.run("status", "--format", "text")[2]
    line = next(x for x in text.splitlines() if x.startswith("  slice s1"))
    assert "Jira filing missing: its Epic and Stories for u1, u2" in line
    assert "Jira filing missing" not in next(x for x in text.splitlines() if "slice s2" in x)
    assert "slice s1 has no Epic" in bolt.run("next")[1]["jira"]
    bolt.run("jira", "--slice", "s1", "--epic", "DAP-11")
    stories(bolt, "u1=DAP-12", "u2=DAP-13")
    text = bolt.run("status", "--format", "text")[2]
    assert "Jira filing missing" not in text


def test_the_bolt_epic_is_shown_as_the_wrapper_when_slices_have_epics(bolt: Bolt) -> None:
    planned(bolt)
    bolt.run("jira", "--epic", "DAP-1")
    bolt.run("jira", "--slice", "s1", "--epic", "DAP-11")
    text = bolt.run("status", "--format", "text")[2]
    assert "Jira: wrapper epic DAP-1, slice epics s1=DAP-11" in text
    assert bolt.state["jira"]["epic"] == "DAP-1"
