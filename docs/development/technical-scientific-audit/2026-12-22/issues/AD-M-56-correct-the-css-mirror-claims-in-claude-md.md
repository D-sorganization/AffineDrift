# AD-M-56: Correct the CSS Mirror Claims in CLAUDE.md

| Field                    | Value                                                                                                                     |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-M-56`                                                                                                                 |
| Severity                 | Low                                                                                                                       |
| Category                 | docs-vs-code                                                                                                              |
| Auditor Confidence       | Confirmed-By-Reading                                                                                                      |
| Independent Verification | Not independently re-verified                                                                                             |
| Domain                   | [AD-M](../domains/AD-M.md) — Findings Still Open From Earlier Reviews                                                     |
| Suggested Issue Template | Bug report                                                                                                                |
| Suggested Labels         | `bug`                                                                                                                     |
| Size                     | S                                                                                                                         |
| Suggested Assignee       | Low-level agent                                                                                                           |
| Wave                     | 3                                                                                                                         |
| Depends On               | None                                                                                                                      |
| Related                  | None                                                                                                                      |
| Shares Files With        | `AD-J-06`, `AD-K-03`, `AD-K-05`, `AD-K-08`, `AD-L-02`, `AD-L-04`, `AD-L-09`, `AD-L-10`, `AD-M-28`, `AD-M-30`              |
| Owner Decision Needed    | No                                                                                                                        |
| Prior Coverage           | F-AD-021 (still present: the step that always skipped was removed from PR CI, but the claim it failed to support remains) |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                            |

## Locations

- `.github/workflows/ci-standard.yml` (lines 126-129)
- `.github/workflows/deploy-website.yml` (lines 169-173)
- `CLAUDE.md` (lines 107, 91)

## Problem

`CLAUDE.md` lists CSS mirror enforcement among CI requirements that "must pass". No PR job checks it. The check
runs in the deploy workflow, after merge.

## Evidence

`CLAUDE.md:91`: "10. CSS mirror enforcement — `css/` must be mirrored in `_site/`"; `:107`: "CI validates that `_site/`
mirrors match." `ci-standard.yml:126-129` (comment): "\"Verify frontend asset sync\" was an always-skip stub … The
real check stays post-render in deploy-website.yml."

## Why It Is Wrong

A contributor believes a mismatch would block the PR. It would fail the deployment instead.

## Impact

Low; `_site/` is generated, so a mismatch is unlikely.

## Fix Specification

1. `CLAUDE.md:91`: "10. CSS mirror check — runs after render in `deploy-website.yml` (not on pull requests)".
2. `CLAUDE.md:107`: "edit in `css/`; the deploy workflow validates the rendered `_site/` mirror."
3. Alternative: run `python3 scripts/sync_frontend_assets.py --check` in the E2E lane after its render step and leave the documentation as it is. Choose one.

## Tests to Add

- None for option 1. For option 3, the lane itself is the test.

## Acceptance Criteria

- [ ] The document and the workflows agree on where the check runs.

## Size and Dependencies

S. Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
