# AD-M-51: Verify Recorded Commit Identifiers Where History Is Available

| Field                    | Value                                                                       |
| ------------------------ | --------------------------------------------------------------------------- |
| Audit ID                 | `AD-M-51`                                                                   |
| Severity                 | Low                                                                         |
| Category                 | validation-gap                                                              |
| Auditor Confidence       | Confirmed-By-Reading                                                        |
| Independent Verification | Not independently re-verified                                               |
| Domain                   | [AD-M](../domains/AD-M.md) — Findings Still Open From Earlier Reviews       |
| Suggested Issue Template | Bug report                                                                  |
| Suggested Labels         | `bug`                                                                       |
| Size                     | S                                                                           |
| Suggested Assignee       | Low-level agent                                                             |
| Wave                     | 3                                                                           |
| Depends On               | None                                                                        |
| Related                  | None                                                                        |
| Shares Files With        | `AD-A-10`, `AD-G-03`, `AD-L-02`, `AD-M-18`, `AD-M-24`, `AD-M-48`, `AD-M-49` |
| Owner Decision Needed    | No                                                                          |
| Prior Coverage           | F-AD-026 (still present, unchanged)                                         |
| Baseline Commit          | `d3e1c0dd8822`                                                              |

## Locations

- `data/trust/claim_registry.json` (lines 25)
- `scripts/regenerate_claim_audit_evidence.py` (lines 267)
- `src/affine_control/ztcf_contract.py` (lines 53)

## Problem

`review_commit`, `verification_commit` and `source_revision` are checked only for being 40 hexadecimal characters.

## Evidence

`ztcf_contract.py:53`: `Field(pattern=r"^[0-9a-f]{40}$")`. `grep -rn "cat-file" scripts src` returns nothing. The
AD-L auditor found that none of the registry's six distinct commits resolve in this 50-commit clone, so their
validity is unknown rather than disproved.

## Why It Is Wrong

A mistyped or invented commit passes.

## Impact

Provenance strings on public trust panels are unverified.

## Fix Specification

1. Add `scripts/check_recorded_commits.py`: collect the three fields from `data/trust/*.json` and `data/ztcf/*.json`; for each run `git cat-file -e <sha>^{commit}`; where a path and SHA-256 are recorded beside the commit, compare the digest of `git show <sha>:<path>`.
2. If `git rev-parse --is-shallow-repository` prints `true`, print the unresolved list and exit 0 with "SKIPPED: shallow clone", never "passed".
3. Run it in a scheduled job that checks out with `fetch-depth: 0`, not in the PR lane.
4. Correct or remove identifiers that do not resolve in a full clone; do not substitute a nearby commit.

## Tests to Add

- `tests/test_check_recorded_commits.py` with a temporary Git repository: a real commit passes, `"0" * 40` fails, a shallow repository reports skipped.

## Acceptance Criteria

- [ ] The scheduled job reports each identifier as resolved or not.

## Size and Dependencies

S. Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
