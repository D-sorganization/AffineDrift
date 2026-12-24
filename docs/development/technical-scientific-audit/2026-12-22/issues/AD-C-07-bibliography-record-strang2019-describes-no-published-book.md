# AD-C-07: Bibliography Record `strang2019` Describes No Published Book

| Field                    | Value                                                                                                  |
| ------------------------ | ------------------------------------------------------------------------------------------------------ |
| Audit ID                 | `AD-C-07`                                                                                              |
| Severity                 | Low                                                                                                    |
| Category                 | docs-vs-code                                                                                           |
| Auditor Confidence       | Confirmed-By-Reading                                                                                   |
| Independent Verification | Not independently re-verified                                                                          |
| Domain                   | [AD-C](../domains/AD-C.md) — The Geometry of Motion, Volume 0: Mathematical and Mechanical Foundations |
| Suggested Issue Template | Bug report                                                                                             |
| Suggested Labels         | `bug`                                                                                                  |
| Size                     | S                                                                                                      |
| Suggested Assignee       | Low-level agent                                                                                        |
| Wave                     | 3                                                                                                      |
| Depends On               | None                                                                                                   |
| Related                  | None                                                                                                   |
| Shares Files With        | `AD-D-01`, `AD-D-03`, `AD-H-01`, `AD-H-02`, `AD-H-07`, `AD-H-08`, `AD-J-04`, `AD-L-02`, `AD-L-08`      |
| Owner Decision Needed    | No                                                                                                     |
| Prior Coverage           | New                                                                                                    |
| Baseline Commit          | `d3e1c0dd8822`                                                                                         |

## Locations

- `CLAUDE.md`
- `articles/The_Geometry_of_Motion/geometry_of_motion.bib` (lines 887-894)
- `data/trust/book_publication_audit.json`
- `data/trust/claim_audit_inventory.json`

## Problem

The record combines the title of one Strang book with the edition, year and publisher of others.

## Evidence

`geometry_of_motion.bib:887-894`:

```bibtex
@book{strang2019,
  note = {Legacy duplicate key retained for backwards compatibility},
  title={Linear Algebra and Its Applications},
  author={Strang, Gilbert},
  edition={5th},
  year={2019},
  publisher={Wellesley-Cambridge Press}
}
```

## Why It Is Wrong

_Linear Algebra and Its Applications_ reached a fourth edition, published in 2006 by Thomson Brooks/Cole (now
Cengage); the publisher's and MathWorks' listings give "4th Edition © 2006". Strang's 2019 Wellesley-Cambridge
Press title is _Linear Algebra and Learning from Data_. His Wellesley-Cambridge textbook with a fifth edition is
_Introduction to Linear Algebra_ (fifth edition 2016, from my own knowledge; the lookup I ran confirmed only
that the sixth is 2023). No book matches all four fields.

Sources consulted: <https://www.cengage.com/c/isbn/9780030105678/>,
<https://au.mathworks.com/academia/books/linear-algebra-and-its-applications-strang.html>,
<https://math.mit.edu/~gs/learningfromdata/>, <https://math.mit.edu/~gs/books/books.html>.

## Impact

Readers of both editions are sent to a book that cannot be found as cited. The print chapter calls it "the
standard reference".

## Fix Specification

1. Replace the record body with the book that matches the chapter's use (the "four fundamental subspaces"
   presentation) and two of the three existing fields:

   ```bibtex
   @book{strang2019,
     note = {Legacy key; the cited work is the 2016 fifth edition},
     title={Introduction to Linear Algebra},
     author={Strang, Gilbert},
     edition={5th},
     year={2016},
     publisher={Wellesley-Cambridge Press}
   }
   ```

   Verify the fifth-edition year against the publisher's page before committing; keep the key so existing
   citations resolve.

2. The file's SHA-256 is recorded in `data/trust/book_publication_audit.json` and
   `data/trust/claim_audit_inventory.json`; run `python3 -m scripts.regenerate_claim_audit_evidence` and commit
   the result.
3. Run the bibliography quality check listed in `CLAUDE.md` and add a change fragment.

## Tests to Add

- None beyond the existing bibliography gate; a metadata-truth test would need network access.

## Acceptance Criteria

- [ ] Title, edition, year and publisher of `strang2019` describe one real book.
- [ ] Trust-ledger digests for `geometry_of_motion.bib` are regenerated.

## Size and Dependencies

S. Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
