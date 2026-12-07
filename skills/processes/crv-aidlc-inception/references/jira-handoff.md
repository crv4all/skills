# Jira handoff

Read when a Slice's Units are set, as the last step of that Slice's Inception: file after `units --set` and before `slice --ready <s>`, and never ahead of time for a Slice that has not reached this point. For a single-Slice Bolt, file after the Delivery Planning checkpoint. Reason: `slice --ready` refuses a multi-Slice Bolt's Slice until its Epic and its Units' Stories are recorded, so Construction never starts on work nobody can see in Jira.

Mapping:
- **Wrapper Epic:** one per Bolt, for the whole work. Recorded with `aidlc_state.py jira --bolt <p> --epic KEY`.
- **Slice Epic:** every Slice (a phase) of a Bolt with more than one non-cancelled Slice is an Epic of its own under the wrapper. Recorded with `aidlc_state.py jira --bolt <p> --slice <s> --epic KEY`. A cancelled Slice needs nothing.
- **Story:** one per Unit, under its Slice's Epic, never directly under the wrapper.
- **Single-Slice (express or bugfix) Bolt:** the Bolt's Epic is enough; no Slice Epic. The Stories' parent is that Epic.
- A user story (`US-n`) never becomes a Jira issue. Reason: a Unit is what a team builds and tracks; user stories are planning detail inside it.

If the Bolt has no Jira, run `aidlc_state.py jira --bolt <p> --off --reason "<why>"` and stop.

## Epics

File the wrapper Epic once (first Slice), then the Slice's Epic. Build the input for `crv-create-jira-epic` from the bodies of `requirements.md` and `hla.md` (when it exists), not from their digests alone, and for a Slice Epic from the Slice's entry in `slice-plan.md`:
- outcome and problem: the Bolt intent (wrapper) or the Slice goal, in plain words, with the problem it removes and who has it;
- scope and out of scope: the Bolt's Slices (wrapper) or the Slice's Units, and what the requirements and the HLA exclude, each by name;
- success criteria: the measurable outcomes of the requirements, or the Slice's definition of done;
- what exists today goes into Problem, and the architecture decisions that bind the work go into Technical notes, each written out in plain words (resolve a cited id with `aidlc_state.py context --bolt <p> --id <id>`); planning ids only under Links, in parentheses after a plain label.

Ask the person for the project and team; never guess them. Record each key as above.

Place the Slice Epic under the wrapper: when the Jira project's hierarchy allows an Epic to have a parent (check create-metadata for the Epic type), set the wrapper as its `parent`; otherwise link them with an issue link and say so. Read it back as `crv-create-jira-epic` does.

## Stories

One input candidate per live Unit of the Slice, in the schema of `crv-create-jira-story`. A Story is read by an engineer with no access to the Bolt, so build each input from the Unit's **full** write-up (`### <unit>` in `unit-of-work.md`, not a digest), the decisions that write-up cites resolved in plain words (`aidlc_state.py context --bolt <p> --id <id>` for each cited id), the Unit's section of `tdd.md` when there is one, the contracts the Unit provides or consumes by name and version (`contract-summary.md`), and the acceptance criteria of the stories mapped to it in `unit-of-work-story-map.md`.

| Field | Value |
| --- | --- |
| `id` | the unit id from `state.json` |
| `summary` | the unit name |
| `parent` | the Slice's Epic key, never the wrapper (for a single-Slice Bolt, the Bolt's Epic key) |
| `goal` | one to three sentences: what is true afterwards and why it matters. `user_story` instead, when the unit serves one persona's stories |
| `context` | at least 60 words: what exists today and what is wrong or missing, the binding decisions written out in words, what the Story unblocks and why in that order |
| `scope` | what is built or decided, by real names: models, tables, seeds, macros, files, contracts, approvals |
| `acceptance_criteria` | the criteria of the stories mapped to the unit, made specific and checkable: name the table, the test, the approver, the number |
| `test_plan` | always: each item with its level (unit, data test, integration, contract, manual review, sign-off) and who verifies |
| `blocked_by`, `blocks` | the unit ids from `unit-of-work-dependency.md`; the reason in words goes in `dependencies` |
| `dependencies` | one line per edge, `Blocked by [[dep:<n>]]: <why>`, and each person or access it waits on |
| `notes` | the target repository, paths, existing models at `origin/main` that matter, contract names and versions, anything ruled out and why |
| `out_of_scope` | only when the unit states it |
| `references` | the Unit write-up, the technical design section, the decision records, each with a plain label and a link; the last item names the Bolt id and the Unit id |

Rules:
- Never set `story_points` or `priority`. People decide them.
- Planning ids (`FR-n`, `US-n`, `AC-n.m`, `D<n>`, `U-n`, `u<n>`, contract numbers) may appear only in `references`, in parentheses after a plain label. Everywhere else write what the id means: deleting the id deletes the meaning.
- Use profile `aidlc` of `crv-create-jira-story` (`lint_story.py --profile aidlc`). It is mandatory: a Story that fails the checker is not filed, and the read-back runs it again on what Jira stored.
- A Story's description is kept in the Bolt at `docs/inception/jira/stories/<unit>-<KEY>.md` (before its key exists, `<unit>.md`, renamed once the key is known). Jira is created or edited from that file only, after the checker passes on it; never edit a Story in Jira and leave the file behind. Sync the Bolt after a change (`aidlc_state.py sync`).
- Show the candidates to the person before filing; `crv-create-jira-story` reads each back.

## After filing

1. Record every key: `aidlc_state.py jira --bolt <p> --unit <u> --story KEY`. `slice --ready` is refused until the Slice's Epic and each Unit's Story are recorded, and Construction of a Unit until its key is.
2. Write the key next to the unit heading in `unit-of-work.md`.
