# AD-M-45: Label Penner's Work as a Review Article

| Field                    | Value                                                                 |
| ------------------------ | --------------------------------------------------------------------- |
| Audit ID                 | `AD-M-45`                                                             |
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
| Prior Coverage           | FP-02 (still present, unchanged)                                      |
| Baseline Commit          | `d3e1c0dd8822`                                                        |

## Locations

- `pages/book-reviews.qmd` (lines 31-33, 31-35)
- `references/affine-drift.bib` (lines 82-89)

## Problem

The page lists "The Physics of Golf (A. Raymond Penner, 2003)" among books to review. It is a journal article.

## Evidence

`pages/book-reviews.qmd:31-33`: "Books under consideration for future review include … <em>The Physics of Golf</em>
(A. Raymond Penner, 2003)". The repository's own record, `references/affine-drift.bib:82-89`, is an `@article` in
Reports on Progress in Physics, DOI 10.1088/0034-4885/66/2/202.

## Why It Is Wrong

The page contradicts the bibliography. _The Physics of Golf_ as a book title belongs to a different author.

## Impact

A reader searches for the wrong work.

## Fix Specification

1. Change the sentence to "Books and review articles under consideration for future review include …" and the entry to "“The physics of golf” (A. Raymond Penner, <em>Reports on Progress in Physics</em>, 2003)".
2. Keep the statement that no review text exists yet.

## Tests to Add

- None; a one-line text correction.

## Acceptance Criteria

- [ ] The entry names the journal and is not called a book.

## Size and Dependencies

S. Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
