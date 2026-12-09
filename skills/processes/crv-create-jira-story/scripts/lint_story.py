# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Check a Jira Story description against the story standard.

Reads one or more Markdown files (one description each), or a JSON object
mapping issue keys to descriptions (--json), and reports every finding as JSON
on stdout. Exit 0: no findings. Exit 1: findings. Exit 2: usage. Exit 3: a file
is missing. [[dep:<n>]] placeholders are findings unless --allow-dep-placeholders is given,
which is for the draft before the create call only.

Profiles:
  default  the opening, Acceptance criteria, Test plan and Dependencies.
  aidlc    also Context, Scope, Technical notes and References, a minimum
           Context length, and no planning ids outside References.
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from pathlib import Path
from typing import Any

LOG = logging.getLogger("lint_story")

PROFILES = {
    "default": {
        "required": ["Acceptance criteria", "Test plan", "Dependencies"],
        "optional": ["Context", "Scope", "Tasks", "Out of scope", "Technical notes", "References"],
        "order": [
            "Context",
            "Scope",
            "Acceptance criteria",
            "Test plan",
            "Dependencies",
            "Tasks",
            "Out of scope",
            "Technical notes",
            "References",
        ],
        "min_context_words": 0,
        "ban_ids": False,
        "unknown_heading_is_finding": False,
    },
    "aidlc": {
        "required": [
            "Context",
            "Scope",
            "Acceptance criteria",
            "Test plan",
            "Dependencies",
            "Technical notes",
            "References",
        ],
        "optional": ["Tasks", "Out of scope"],
        "order": [
            "Context",
            "Scope",
            "Acceptance criteria",
            "Test plan",
            "Dependencies",
            "Tasks",
            "Out of scope",
            "Technical notes",
            "References",
        ],
        "min_context_words": 60,
        "ban_ids": True,
        "unknown_heading_is_finding": True,
    },
}

MIN_OPENING_WORDS = 12
TEST_LEVELS = re.compile(
    r"\b(unit|data test|data tests|dbt test|integration|contract|manual|review|"
    r"sign-off|sign off|approval|end-to-end|e2e|smoke|regression|parity|reconciliation)\b",
    re.IGNORECASE,
)
CHECKBOX = re.compile(r"^\s*[-*]\s+\\?\[[ xX]?\\?\]")

# Planning and specification ids a Jira reader cannot resolve.
PLANNING_IDS = [
    ("requirement or story id", re.compile(r"\b(?:FR|NFR|US|UC|BR|AC)-\d+(?:\.\d+)?\b")),
    ("unit, slice or decision id", re.compile(r"\b[DUS]-\d+\b")),
    ("specification test or rule id", re.compile(r"\b[A-Z]{1,2}-[A-Z]\d+\b")),
    ("decision id", re.compile(r"\bD\d{1,4}\b")),
    ("unit or slice id", re.compile(r"(?<![/\w])[us]\d{1,3}\b(?!:)")),
    ("specification id", re.compile(r"\bv\d+(?:\.\d+)?-[A-Z]\d+\b")),
    ("specification entity or gate id", re.compile(r"\b[ECG]\d{1,3}\b")),
    ("contract number", re.compile(r"\bcontracts?\s+\d+\b", re.IGNORECASE)),
]
GENERIC = [
    ("placeholder", re.compile(r"\b(?:TBD|TODO|N/A)\b")),
    ("em or en dash", re.compile("[\u2014\u2013]")),
    ("arrow", re.compile(r"->|=>|→")),
    ("unfilled dependency placeholder", re.compile(r"\[\[dep:\d+\]\]")),
]


def words(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9][\w'`.-]*", text))


def split_sections(text: str) -> tuple[str, list[tuple[str, int, list[str]]]]:
    """Return the opening text and (heading, line number, body lines) per H2."""
    opening: list[str] = []
    sections: list[tuple[str, int, list[str]]] = []
    in_fence = False
    for number, line in enumerate(text.splitlines(), start=1):
        if line.strip().startswith("```"):
            in_fence = not in_fence
        heading = None if in_fence else re.match(r"^#{1,3}\s+(.+?)\s*#*\s*$", line)
        if heading:
            name = re.sub(r"\s*\(optional\)\s*$", "", heading.group(1)).strip()
            sections.append((name, number, []))
        elif sections:
            sections[-1][2].append(line)
        else:
            opening.append(line)
    return "\n".join(opening), sections


def strip_code_fences(lines: list[str]) -> list[tuple[int, str]]:
    kept, in_fence = [], False
    for offset, line in enumerate(lines):
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            kept.append((offset, line))
    return kept


def lint(text: str, profile: dict[str, Any]) -> list[dict]:
    findings: list[dict] = []

    def add(rule: str, line: int, detail: str) -> None:
        findings.append({"rule": rule, "line": line, "detail": detail})

    opening, sections = split_sections(text)
    if words(opening) < MIN_OPENING_WORDS:
        add(
            "opening",
            1,
            f"the opening paragraph has {words(opening)} words; at least "
            f"{MIN_OPENING_WORDS} saying what is true afterwards and why",
        )
    if re.search(r"^\s*As a developer\b", opening, re.IGNORECASE | re.MULTILINE):
        add("opening", 1, "'As a developer' is a goal shaped like a user story; state the goal")

    names = [s[0] for s in sections]
    known = set(profile["required"]) | set(profile["optional"])
    for name, number, _ in sections:
        if name not in known and profile["unknown_heading_is_finding"]:
            add(
                "heading",
                number,
                f"'{name}' is not a heading of the standard ({', '.join(profile['order'])})",
            )
    for name in profile["required"]:
        if name not in names:
            add("missing-section", 0, f"required section '## {name}' is missing")
    if len(set(names)) != len(names):
        add("heading", 0, "a heading appears twice")
    order = [n for n in names if n in profile["order"]]
    if order != sorted(order, key=profile["order"].index):
        add("order", 0, f"sections out of order: {order}; expected order {profile['order']}")

    for name, number, body in sections:
        content = "\n".join(line for _, line in strip_code_fences(body)).strip()
        if not content:
            add("empty-section", number, f"'## {name}' is empty")
            continue
        if content.lower().rstrip(".") == "none" and name not in ("Dependencies", "Out of scope"):
            add("empty-section", number, f"'## {name}' says only None")
        if name == "Context" and words(content) < profile["min_context_words"]:
            add(
                "context-too-thin",
                number,
                f"Context has {words(content)} words; at least {profile['min_context_words']}: "
                "what exists today, the decisions that bind the work in plain words, "
                "and what it unblocks",
            )
        if name == "Acceptance criteria" and not any(CHECKBOX.match(line) for line in body):
            add("acceptance-criteria", number, "no '- [ ]' criterion")
        if name == "Test plan" and not TEST_LEVELS.search(content):
            add(
                "test-plan",
                number,
                "no test level named (unit, data test, integration, contract, "
                "manual review, sign-off)",
            )
        if name == "References":
            for offset, line in strip_code_fences(body):
                item = line.strip()
                if (
                    item.startswith(("-", "*"))
                    and "http" in item
                    and words(re.sub(r"https?://\S+", "", item)) < 2
                ):
                    add(
                        "reference-label",
                        number + offset + 1,
                        f"reference without a plain label: {item[:80]}",
                    )

    # Line-level rules, outside fenced code.
    _, all_sections = split_sections(text)
    references_lines: set[int] = set()
    for name, number, body in all_sections:
        if name == "References":
            references_lines.update(range(number, number + len(body) + 1))
    in_fence = False
    for number, line in enumerate(text.splitlines(), start=1):
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        # HTML comments are not rendered in Jira (for example the generated
        # aidlc-refs block markers); their '-->' is not an arrow in the text.
        line = re.sub(r"<!--.*?-->", "", line)
        for rule, pattern in GENERIC:
            if profile.get("allow_dep_placeholders") and rule == "unfilled dependency placeholder":
                continue
            hit = pattern.search(line)
            if hit:
                add(rule, number, f"'{hit.group(0)}' in: {line.strip()[:100]}")
        if profile["ban_ids"] and number not in references_lines:
            scrubbed = re.sub(r"https?://\S+", "", line)
            for rule, pattern in PLANNING_IDS:
                for hit in pattern.finditer(scrubbed):
                    add(
                        "planning-id",
                        number,
                        f"{rule} '{hit.group(0)}' outside References; "
                        f"write what it means: {line.strip()[:100]}",
                    )
    return findings


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.WARNING, stream=sys.stderr, format="%(levelname)s %(message)s"
    )
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("files", nargs="*", type=Path, help="Markdown files, one description each")
    parser.add_argument(
        "--json", type=Path, help="a JSON object mapping issue keys to descriptions"
    )
    parser.add_argument("--profile", choices=sorted(PROFILES), default="default")
    parser.add_argument(
        "--min-context-words", type=int, help="override the profile's minimum Context length"
    )
    parser.add_argument(
        "--allow-dep-placeholders",
        action="store_true",
        help="accept [[dep:<n>]] placeholders (before the create call; never on a read-back)",
    )
    args = parser.parse_args(argv)
    if not args.files and not args.json:
        parser.error("give Markdown files or --json")

    profile = dict(PROFILES[args.profile])
    if args.min_context_words is not None:
        profile["min_context_words"] = args.min_context_words

    profile["allow_dep_placeholders"] = args.allow_dep_placeholders

    sources: list[tuple[str, str]] = []
    for path in args.files:
        if not path.is_file():
            LOG.error("missing file: %s", path)
            return 3
        sources.append((str(path), path.read_text(encoding="utf-8")))
    if args.json:
        if not args.json.is_file():
            LOG.error("missing file: %s", args.json)
            return 3
        try:
            data = json.loads(args.json.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            LOG.error("--json is not valid JSON: %s", exc)
            return 2
        if not isinstance(data, dict):
            LOG.error("--json must hold an object of key: description")
            return 2
        sources.extend((str(key), str(value or "")) for key, value in data.items())

    results = [{"source": name, "findings": lint(text, profile)} for name, text in sources]
    ok = all(not r["findings"] for r in results)
    sys.stdout.write(
        json.dumps({"ok": ok, "profile": args.profile, "results": results}, indent=2) + "\n"
    )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
