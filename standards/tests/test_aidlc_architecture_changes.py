"""``status`` calls out architecture changes: decisions recorded since this machine last looked.

The blueprint is too large for everyone to re-read, so a person sees what changed in it
when they look at a Bolt, departures from it first, and only once.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pytest
from test_aidlc_state import Bolt, open_bolt

HEADER = "| Id | Section | Decision | Reason | Source | Flag |\n|---|---|---|---|---|---|\n"


def day(offset: int) -> str:
    return (dt.date.today() - dt.timedelta(days=offset)).isoformat()


def record(bolt: Bolt, *rows: str) -> None:
    path = bolt.path / "architecture" / "tdd-decisions.md"
    path.parent.mkdir(exist_ok=True)
    path.write_text("# TDD decision record\n\n" + HEADER + "".join(rows), encoding="utf-8")


def row(ident: str, decision: str, date: str, flag: str = "direction") -> str:
    return f"| {ident} | Intake | {decision} | because | Ann, {date}; session | {flag} |\n"


def text(bolt: Bolt) -> str:
    code, _, out = bolt.run("status", "--format", "text")
    assert code == 0, out
    return out


@pytest.fixture
def bolt(tmp_path: Path) -> Bolt:
    done = open_bolt(tmp_path)
    assert done.returncode == 0, done.stderr
    return Bolt(tmp_path, Path(json.loads(done.stdout)["bolt"]))


def test_a_first_look_shows_the_last_week_departures_first(bolt: Bolt) -> None:
    record(
        bolt,
        row("D1", "Old choice.", day(30)),
        row("D2", "Land extracts in `intake_dev`, superseding [D1].", day(1)),
        row("D3", "Skip the token service.", day(2), flag="departure"),
    )
    shown = text(bolt)
    assert "Architecture changes in the last 7 days (2):" in shown
    lines = shown.splitlines()
    first = lines.index("Architecture changes in the last 7 days (2):")
    assert lines[first + 1].startswith("  ! D3 departure [Intake]: Skip the token service.")
    assert lines[first + 2] == (
        f"    D2 direction [Intake]: Land extracts in intake_dev, superseding [D1]. "
        f"| Ann, {day(1)} | changes D1"
    )
    assert not any(line.startswith(("  ! D1 ", "    D1 ")) for line in lines)  # a month old


def test_status_shows_each_change_once_per_machine(bolt: Bolt) -> None:
    record(bolt, row("D1", "First.", day(0)))
    assert "D1 direction" in text(bolt)
    assert "Architecture changes" not in text(bolt)  # seen
    local = json.loads((bolt.root / ".aidlc-local.json").read_text(encoding="utf-8"))
    assert local["seen"] == {"2026-01-05-demo": 1}
    record(bolt, row("D1", "First.", day(0)), row("D2", "Second.", day(40), flag="contested"))
    shown = text(bolt)
    assert "Architecture changes after D1 (1):" in shown and "! D2 contested" in shown
    assert "D1 direction" not in shown


def test_json_reports_without_marking_seen(bolt: Bolt) -> None:
    record(bolt, row("D7", "Seven.", day(0)))
    code, data, _ = bolt.run("status")
    assert code == 0
    changes = data["architecture_changes"]
    assert changes["highest"] == 7 and [r["id"] for r in changes["decisions"]] == ["D7"]
    assert not (bolt.root / ".aidlc-local.json").exists()
    assert "D7 direction" in text(bolt)


def test_a_bolt_without_decisions_shows_nothing(bolt: Bolt) -> None:
    assert "Architecture changes" not in text(bolt)
    assert not (bolt.root / ".aidlc-local.json").exists()


def test_a_busy_week_stays_a_short_resume(bolt: Bolt) -> None:
    record(bolt, *(row(f"D{n}", "A choice " * 30, day(0)) for n in range(1, 31)))
    block = text(bolt).split("Architecture changes", 1)[1].splitlines()
    shown = [line for line in block[1:] if line.startswith(("  ! D", "    D"))]
    assert len(shown) == 5 and all(len(line) < 140 for line in shown)
    assert block[6] == "    and 25 more in architecture/tdd-decisions.md"
