# Story standard

A Jira Story is read by an engineer who picks it up next sprint with no memory of the
planning, no access to the planning ids, and maybe no time to open the planning documents.
The description alone must say why the work exists, what to build, how anyone will know it
is done, and where to look for more.

`scripts/lint_story.py` checks this standard mechanically. It runs before a story is
created or edited and again on the read-back. Two profiles:

- `default`: the opening, `## Acceptance criteria`, `## Test plan` and `## Dependencies`
  are required. Context, Scope, Tasks, Out of scope, Technical notes and References are
  optional, and an unknown heading is allowed.
- `aidlc`: for stories that come from a planning process (AI-DLC). Context, Scope, Technical
  notes and References are also required, Context has at least 60 words, an unknown heading
  is a finding, and planning ids outside References are findings.

## Sections, in this order

1. **Opening paragraph, no heading.** One to three sentences: what is true when the story is
   done, and why that matters. Not "As a developer, I want".
2. **`## Context`** (required under `aidlc`). Why this story exists. Say:
   - what exists today (the current models, tables, jobs or gaps, named) and what is wrong
     or missing;
   - the decisions already taken that bind this work, each written out in plain words ("The
     resolver keeps every override in an append-only ledger, so a correction never deletes
     history"), never as a bare id;
   - where the story sits: what it unblocks and why in that order.

   At least 60 words under `aidlc`. Usually two to four short paragraphs.
3. **`## Scope`** (required under `aidlc`). What is built or decided, concretely: the models,
   tables, seeds, macros, files, contracts, approvals, by their real names. Bullets.
4. **`## Acceptance criteria`** (required). `- [ ]` items, each checkable by someone who did
   not do the work and specific enough to fail. Name the table, the test, the approver, the
   number.
5. **`## Test plan`** (required). How it is verified, at which level (unit, data test,
   integration, contract, manual review, sign-off), and by whom. Bullets, `- <Level>: <what>`.
6. **`## Dependencies`** (required). `Blocked by ABC-n: <why, in words>`, `Blocks ABC-n: <why>`,
   and the people or access it waits on. `None` only when there is none.
7. **`## Tasks`** (optional). Only steps the source gave.
8. **`## Out of scope`** (optional). What a reader would assume is included but is not, and
   where it is done instead (with the Jira key).
9. **`## Technical notes`** (required under `aidlc` for work in a repository). Repository,
   paths, existing models at `origin/main` that matter, contract names and versions, a
   sample query or column list when short, and anything already ruled out with the reason.
10. **`## References`** (required under `aidlc`). Bullets, each `<plain label>: <link>`.
    Planning ids are allowed here only, in parentheses after the label, for traceability:
    `Decision: the claim resolver keeps an override ledger (D101): <link>`. Always include the
    write-up of the work and its technical design section. The last line carries the
    planning identifiers that locate the work in the plan.

## Words

- **No planning ids outside References**: requirement, story, acceptance-criterion, decision,
  unit and slice ids (`FR-n`, `US-n`, `AC-n.m`, `D<n>`, `U-n`, `S-n`, `u<n>`, `s<n>`),
  contract numbers (`contract 6`), and a specification's own ids (`v5.1-D04`, `E27`, `G2`).
  Write what they mean. If a specification id is the only name the team uses for something,
  write the meaning first and the id once, in parentheses, in References.
- **Jira keys are fine anywhere** (`ABC-15`). Real names of tables, models, macros, files and
  schemas are fine in backticks.
- No `TBD`, `TODO`, `N/A`, no em or en dash, no arrows, no emoji. Short sentences, present
  tense, active voice. The padding patterns are in [issue-writing.md](issue-writing.md).
- No invented facts. Every fact comes from the plan's documents, the technical design, the
  specification input or the code at `origin/main`. Unknown is written as "Not yet decided:
  <who decides>".
- Never restate the Epic; link it.

## Mechanical check

```bash
python3 <this skill's directory>/scripts/lint_story.py --profile aidlc <files>
python3 <this skill's directory>/scripts/lint_story.py --profile aidlc --json <key-to-description.json>
```

Exit `0` clean, `1` findings (JSON on stdout, one entry per finding with rule, line and
detail), `2` usage, `3` a file is missing. Before the create call a draft may still hold
`[[dep:<n>]]` placeholders: add `--allow-dep-placeholders`. On a read-back never add it, so a
placeholder left behind is a finding.
