# AD-M-30: Give the Linters and Type Checker One Version Each

| Field                    | Value                                                                                                                              |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-M-30`                                                                                                                          |
| Severity                 | Low                                                                                                                                |
| Category                 | architecture                                                                                                                       |
| Auditor Confidence       | Confirmed-By-Reading                                                                                                               |
| Independent Verification | Not independently re-verified                                                                                                      |
| Domain                   | [AD-M](../domains/AD-M.md) — Findings Still Open From Earlier Reviews                                                              |
| Suggested Issue Template | Bug report                                                                                                                         |
| Suggested Labels         | `bug`                                                                                                                              |
| Size                     | S                                                                                                                                  |
| Suggested Assignee       | Low-level agent                                                                                                                    |
| Wave                     | 3                                                                                                                                  |
| Depends On               | None                                                                                                                               |
| Related                  | None                                                                                                                               |
| Shares Files With        | `AD-B-06`, `AD-J-06`, `AD-K-03`, `AD-K-05`, `AD-K-08`, `AD-L-02`, `AD-L-04`, `AD-L-09`, `AD-L-10`, `AD-M-28`, `AD-M-56`, `AD-M-58` |
| Owner Decision Needed    | No                                                                                                                                 |
| Prior Coverage           | F-AD-012 (still present; the gap has widened)                                                                                      |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                     |

## Locations

- `.github/workflows/ci-standard.yml` (lines 106)
- `requirements.txt` (lines 29-32)

## Problem

The same tools run at three different versions depending on whether they come from `requirements.txt`, the CI
static lane or pre-commit.

## Evidence

| Tool   | `requirements.txt` | `ci-standard.yml:106` | `.pre-commit-config.yaml` |
| ------ | ------------------ | --------------------- | ------------------------- |
| ruff   | 0.17.8             | 0.15.6                | v0.15.7                   |
| black  | 26.12.0            | 26.3.1                | 26.3.1                    |
| mypy   | 2.5.0              | 1.19.1                | v1.13.0                   |
| bandit | 1.9.4              | 1.7.7                 | 1.7.7                     |

## Why It Is Wrong

`AGENTS.md` requires a local pass before pushing. With different versions a local pass does not predict CI.

## Impact

Lost CI cycles and formatting churn; no scientific effect.

## Fix Specification

1. Treat `requirements.txt` as the source. In `ci-standard.yml:106` replace the literal versions with `pip install -r requirements-lint.txt`, a new file that holds the pinned linter lines and is included from `requirements.txt` with `-r`.
2. Set the pre-commit `rev:` values to the same versions.
3. Add `scripts/check_tool_pins.py`: parse the three files and fail when any of ruff, black, mypy, bandit differ. Call it in the static lane.
4. Land any reformatting caused by the version change in a separate commit.
5. Do not change rule selections in the same PR.

## Tests to Add

- `tests/test_check_tool_pins.py`: matching pins → 0; one changed `rev:` → 1 and the tool named in the output.

## Acceptance Criteria

- [ ] `python3 scripts/check_tool_pins.py` exits 0 on `main` and runs in CI.

## Size and Dependencies

S. Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
