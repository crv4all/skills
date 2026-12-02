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

File the wrapper Epic once (first Slice), then the Slice's Epic. Build the input for `crv-create-jira-epic` from the digests of `requirements.md` and `hla.md` (when it exists) and, for a Slice Epic, the Slice's entry in `slice-plan.md`:
- outcome and problem: the Bolt intent (wrapper) or the Slice goal, in plain words;
- scope and out of scope: the Bolt's Slices (wrapper) or the Slice's Units and what the requirements exclude;
- success criteria: the measurable outcomes of the requirements, or the Slice's definition of done.

Ask the person for the project and team; never guess them. Record each key as above.

Place the Slice Epic under the wrapper: when the Jira project's hierarchy allows an Epic to have a parent (check create-metadata for the Epic type), set the wrapper as its `parent`; otherwise link them with an issue link and say so. Read it back as `crv-create-jira-epic` does.

## Stories

One input candidate per live Unit of the Slice, in the schema of `crv-create-jira-story`:

| Field | Value |
| --- | --- |
| `id` | the unit id from `state.json` |
| `summary` | the unit name |
| `parent` | the Slice's Epic key, never the wrapper (for a single-Slice Bolt, the Bolt's Epic key) |
| `goal` | for a technical unit: one sentence on what is true afterwards and why |
| `user_story` | instead of `goal`, when the unit serves one persona's stories |
| `acceptance_criteria` | the texts of the acceptance criteria of the stories mapped to the unit in `unit-of-work-story-map.md` |
| `blocked_by` | the ids of the units it depends on, from `unit-of-work-dependency.md` |
| `notes` | the target repository, the contracts it provides or consumes, and the Bolt id |
| `out_of_scope` | only when the unit states it |

Rules:
- Never set `story_points` or `priority`. People decide them.
- Write no planning ids (`FR-n`, `US-n`, `AC-n.m`, `D<n>`) in summary, goal, criteria or tasks. Jira readers do not know them. The Bolt id in `notes` is the only pointer back.
- Show the candidates to the person before filing; `crv-create-jira-story` reads each back.

## After filing

1. Record every key: `aidlc_state.py jira --bolt <p> --unit <u> --story KEY`. `slice --ready` is refused until the Slice's Epic and each Unit's Story are recorded, and Construction of a Unit until its key is.
2. Write the key next to the unit heading in `unit-of-work.md`.
