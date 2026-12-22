# AD-M-55: Describe the DRY and Contract Gates as What They Check

| Field                    | Value                                                                 |
| ------------------------ | --------------------------------------------------------------------- |
| Audit ID                 | `AD-M-55`                                                             |
| Severity                 | Low                                                                   |
| Category                 | docs-vs-code                                                          |
| Auditor Confidence       | Confirmed-By-Reading                                                  |
| Independent Verification | Not independently re-verified                                         |
| Domain                   | [AD-M](../domains/AD-M.md) — Findings Still Open From Earlier Reviews |
| Suggested Issue Template | Bug report                                                            |
| Suggested Labels         | `bug`                                                                 |
| Size                     | S                                                                     |
| Suggested Assignee       | Low-level agent                                                       |
| Wave                     | 3                                                                     |
| Depends On               | None                                                                  |
| Related                  | None                                                                  |
| Shares Files With        | None                                                                  |
| Owner Decision Needed    | No                                                                    |
| Prior Coverage           | F-AD-019 (still present, unchanged)                                   |
| Baseline Commit          | `d3e1c0dd8822`                                                        |

## Locations

- `CLAUDE.md` (lines 127, 86)
- `config/contract_coverage_rules.json`
- `scripts/add_meta_descriptions.py`
- `scripts/check_contract_coverage.py` (lines 36-42, 38)
- `scripts/check_dependency_boundaries.py` (lines 84-90, 86)
- `scripts/check_dry_adoption.py` (lines 37-41)
- `scripts/generate_feed.py`

## Problem

`CLAUDE.md` lists "DRY adoption tracking — duplication metrics monitored". The script checks that three strings
occur in two files. The contract gate checks four strings in four files and reports `files_scanned=0`.

## Evidence

`check_dry_adoption.py:37-41`: three `(path, token)` pairs covering `scripts/generate_feed.py` and
`scripts/add_meta_descriptions.py`. `check_contract_coverage.py:38` and `check_dependency_boundaries.py:86`:
`files_scanned=0`. `config/contract_coverage_rules.json` has four rules.

## Why It Is Wrong

No duplication metric is computed. Nine copies of RK4 (AD-M-33) pass this gate.

## Impact

The instructions tell agents that CI would catch duplication.

## Fix Specification

1. `CLAUDE.md:86`: "5. Shared-helper check — two scripts must keep using the shared content utilities (no duplication metric is computed)".
2. `CLAUDE.md:127`: replace "CI tracks duplication." with "CI does not measure duplication; reviewers do."
3. Report the real number of files read instead of 0 in the two other scripts.
4. Do not add a clone detector in the same change.

## Tests to Add

- For each script, assert that the reported count equals the number of configured rules or files.

## Acceptance Criteria

- [ ] No document claims a duplication metric that does not exist; no gate reports zero files scanned.

## Size and Dependencies

S. Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
