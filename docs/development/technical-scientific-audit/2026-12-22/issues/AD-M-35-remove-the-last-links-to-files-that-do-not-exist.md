# AD-M-35: Remove the Last Links to Files That Do Not Exist

| Field                    | Value                                                                                |
| ------------------------ | ------------------------------------------------------------------------------------ |
| Audit ID                 | `AD-M-35`                                                                            |
| Severity                 | Medium                                                                               |
| Category                 | docs-vs-code                                                                         |
| Auditor Confidence       | Confirmed-Reproduced                                                                 |
| Independent Verification | Not independently re-verified                                                        |
| Domain                   | [AD-M](../domains/AD-M.md) — Findings Still Open From Earlier Reviews                |
| Suggested Issue Template | Bug report                                                                           |
| Suggested Labels         | `bug`                                                                                |
| Size                     | S                                                                                    |
| Suggested Assignee       | Low-level agent                                                                      |
| Wave                     | 2                                                                                    |
| Depends On               | None                                                                                 |
| Related                  | None                                                                                 |
| Shares Files With        | `AD-A-03`                                                                            |
| Owner Decision Needed    | No                                                                                   |
| Prior Coverage           | F-AD-022 (partly fixed: the ten-workflow Jules section is gone, `AGENTS.md:113-117`) |
| Baseline Commit          | `d3e1c0dd8822`                                                                       |

## Locations

- `AGENTS.md` (lines 125)
- `CLAUDE.md` (lines 123, 127)
- `docs/development/code-style-guide.md`
- `docs/development/dry-improvements.md`
- `docs/development/logging-standard.md`
- `src/affine_control/ddp.py` (lines 7-9, 9)

## Problem

The agent instructions still tell every contributor to run a script that is not in the repository and link two
missing standards documents. A source docstring links a missing issue file.

## Evidence

`AGENTS.md:125`: "Run `python -m scripts.pre_pr` before pushing." `ls scripts/pre_pr.py` → No such file.
`CLAUDE.md:123`: "See `.logging-standard.md` for full details." → missing. `CLAUDE.md:127`: "(see
`.dry-improvements.md`)" → missing. `ddp.py:9` links
`docs/assessments/issues/ISSUE_Completist_Critical_DDPMock_2026-01-30.md` → missing.

## Why It Is Wrong

A mandatory step that cannot run is skipped, and agents learn to skip mandatory steps.

## Impact

Every agent session reads these files first. The pre-push instruction fails with a module error.

## Fix Specification

1. The `AGENTS.md:125` line sits in a block synchronised from Repository_Management; do not edit it here. Either add `scripts/pre_pr.py` as a thin runner of the commands under "Pre-Push Quality Gate" in `AGENTS.md`, or ask Repository_Management to exempt this repository.
2. `CLAUDE.md:123`: delete the sentence, or point to `docs/development/code-style-guide.md` if it covers logging.
3. `CLAUDE.md:127`: delete "(see `.dry-improvements.md`)".
4. `ddp.py:7-9`: remove the reference (also covered by AD-M-02).
5. Add `scripts/check_agent_doc_paths.py`: extract back-ticked and linked repository paths from `AGENTS.md` and `CLAUDE.md`, including `python -m scripts.x` module forms, and fail when one does not exist. Allow globs and placeholders such as `<n>`.

## Tests to Add

- `tests/test_agent_doc_paths.py::test_live_docs_resolve` and `::test_missing_module_is_reported` (temporary file naming `scripts.nope`).

## Acceptance Criteria

- [ ] Every path and module named in the two files resolves.
- [ ] The check runs in the static lane.

## Size and Dependencies

S. Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
