# AD-M-28: Report Prose-Presence Tests Separately From Behavioural Tests

| Field                    | Value                                                                                                                              |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-M-28`                                                                                                                          |
| Severity                 | Low                                                                                                                                |
| Category                 | validation-gap                                                                                                                     |
| Auditor Confidence       | Confirmed-By-Reading                                                                                                               |
| Independent Verification | Not independently re-verified                                                                                                      |
| Domain                   | [AD-M](../domains/AD-M.md) — Findings Still Open From Earlier Reviews                                                              |
| Suggested Issue Template | Bug report                                                                                                                         |
| Suggested Labels         | `bug`                                                                                                                              |
| Size                     | M                                                                                                                                  |
| Suggested Assignee       | Low-level agent                                                                                                                    |
| Wave                     | 3                                                                                                                                  |
| Depends On               | `AD-L-02`                                                                                                                          |
| Related                  | None                                                                                                                               |
| Shares Files With        | `AD-B-06`, `AD-J-06`, `AD-K-03`, `AD-K-05`, `AD-K-08`, `AD-L-02`, `AD-L-04`, `AD-L-09`, `AD-L-10`, `AD-M-30`, `AD-M-56`, `AD-M-58` |
| Owner Decision Needed    | No                                                                                                                                 |
| Prior Coverage           | F-AD-006 (still present). A `content_lint` marker and lane exist, but most prose tests do not use it                               |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                     |

## Locations

- `.github/workflows/ci-standard.yml` (lines 507)
- `pyproject.toml` (lines 70)

## Problem

Most test files read repository text and assert that phrases are present or absent. They run in the same lane and
count toward the same total as numerical tests, so the headline test count says little about the physics.

## Evidence

Recount today: 663 test files call `read_text`; 54 files use the `content_lint` marker; `pyproject.toml:70`
excludes `content_lint` from the default run; `ci-standard.yml:507` runs it separately. No `tests/content/`
directory exists.
(Some of the 663 read fixtures or source rather than prose; the number is an upper bound.)

## Why It Is Wrong

A phrase test passes when the wrong equation is printed next to the right phrase, and fails on harmless edits. It
is useful as a lint, not as evidence that a claim is correct.

## Impact

Reviewers and ledgers count phrase tests as verification (see AD-M-01).

## Fix Specification

1. Add `scripts/classify_content_tests.py`: parse each test file with `ast`; classify a test function as content-only when every `assert` in it is a string membership test or string comparison on text obtained from `read_text()` of a `.qmd`, `.md`, `.tex`, `.html` or `.json` path under the repository.
2. Print a table of content-only versus behavioural tests per directory and write `config/content_test_baseline.json`.
3. Fail in CI only when a _new_ content-only test lacks the `content_lint` marker. Do not require migrating existing files; the repository's ratchet rule forbids backfill mandates.
4. In `scripts/check_claim_evidence_execution.py` (AD-M-01) reject a claim whose only bound tests are content-only.

## Tests to Add

- `tests/test_classify_content_tests.py`: one fixture file with a phrase assertion (content-only), one with `pytest.approx` (behavioural), one mixed (behavioural).

## Acceptance Criteria

- [ ] CI prints the two counts separately.
- [ ] A new unmarked phrase-only test fails the check; existing ones do not.

## Size and Dependencies

M (about 200 lines). Useful after AD-M-01.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
