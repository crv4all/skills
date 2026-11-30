# AI-DLC core rules

The engineer talks in plain requests; you run the commands and never ask for a flag, a state field or an id rule.

## Where things live

- A **Bolt** (`bolts/<date>-<slug>/`) is one initiative: one architecture, Slices over time, Units inside Slices. Change `state.json` only through `scripts/aidlc_state.py`.
- Documents live in the Bolt; code and tests in the target repositories, edited in place. Shared code knowledge is `codekb/<repo>/` at the planning repo root (`root:` paths in `inputs`).
- Start with `status` and `inputs --stage <stage>`. Read `full` files; of `digest` files only the `## Digest`; nothing else unless a question needs it.

## A stage runs in four steps

Ask, Analyse, Produce, Checkpoint. Each can be its own session; end a step with one line on what comes next. The brief for a stage names the Bolt path, stage, step and reference and gives the facts the engineer stated. It never says how many questions to ask; standing answers belong in `docs/presets.md`.

## Questions

- Investigate first: code, tests, configuration, documents, `codekb/`, decisions, the HLA, `docs/presets.md`, earlier answers. What they settle is not asked: list it under `## Already answered` with its source (file and line, or `preset P-n`).
- Class what remains. **Critical** (security, compliance, irreversible, data loss) and **material** (business meaning, public contracts, architecture, other people's work) are asked, with a `Class:` line. **Reversible** and **trivial** choices are decided from conventions and listed under `## Assumed`, each ending `because ... Confirmed by: <who>.`: `the engineer` when the Bolt's engineer must confirm it before the stage passes, otherwise a role, team or later stage.
- No quota, no forced question: a layer, category or stage with nothing open gets none, and no question file.
- A question has: one or two lines of context, 2 to 5 options lettered from A, a last `X) Other (describe)`, a `Recommended:` line with the reason, and an empty `Answer:` line. Questions live in the file, not only in chat.
- Analyse answers: run `lint_questions.py`; look for blanks, vague words, contradictions with each other, the HLA or an ADR, merged options, undefined terms. Follow up in `<stage>-clarifications.md`; never guess a gap.

## Artifacts

- Start with `## Digest`, at most 10 lines. Facts carry a source (path, answer id, ADR id); mark unchecked ones `unverified`. Diagrams are Mermaid with a paragraph under them. Depth changes detail, not which artifacts exist.
- Decision ids (`D<n>`) come from `aidlc_state.py decision-id`. Reserve them once per stage with the full count; an unused id is a gap, listed as unused in the decision record and never reused. If it says the ids were not reserved, tell the engineer to fix the connection and run it again. Other ids never change: `FR-n`, `NFR-n`, `US-n`, `AC-n.m`, `U-n`, `BR-n`; declare one at the start of a heading or table row.

## Checkpoint

Run `aidlc_state.py gate --stage <s> [--unit <u> | --slice <sl>] --approve`.

- A finding (missing artifact or digest, open question, missing or failed `Verdict:`) is a fact. Report it, fix the files, never pass it. A failed run keeps the stage open.
- Nothing technical open and no material question: it passes. Say so in one line and go on.
- The gate refuses while an assumption names the engineer as confirmer. Show those to the engineer, then run it again with `--note "<their words>"`. After the pass, say in one line how many assumptions others confirm.
- A material choice is open: ask once with your recommendation and the alternatives; on "proceed", run it with `--note "<the direction>"`. No second question.
- HLA and TDD headers record the organisation's own review. It never conditions a stage; never edit `status` or `signed_off_*` to proceed.

## Changed inputs and rework

- On resume and before a checkpoint read the `context` report (in `next`, `brief` and the gate result; in full: `context --bolt <p> --unit <u>` or `--slice <sl>`). Empty: carry on. Otherwise explain what changed and the likely impact, recommend whether to revise, continue what is unaffected, and record the conclusion with `context ... --note "<conclusion>"`. `context --id D63` says who relies on an id.
- A passed Unit stage (or Slice stage) is reopened with `gate ... --request-changes --note "<why>"`. A Bolt-level stage is not: change the document with new ids and `context` tells the Units that rely on it.

## Saving

The log is engineering context: record directions and conclusions in notes, do not narrate. Commands save and share the work and queue behind other sessions. If a result says it is saved here and not shared yet, say so plainly.

## People

If a step needs a person (access, a decision, a meeting), write **HUMAN TASK** with what and from whom, and stop.
