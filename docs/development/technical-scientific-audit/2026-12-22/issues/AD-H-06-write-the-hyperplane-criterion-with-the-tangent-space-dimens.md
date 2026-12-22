# AD-H-06: Write the Hyperplane Criterion With the Tangent-Space Dimension

| Field                    | Value                                                                                                                    |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------ |
| Audit ID                 | `AD-H-06`                                                                                                                |
| Severity                 | Low                                                                                                                      |
| Category                 | scientific-accuracy                                                                                                      |
| Auditor Confidence       | Confirmed-By-Reading                                                                                                     |
| Independent Verification | Not independently re-verified                                                                                            |
| Domain                   | [AD-H](../domains/AD-H.md) — Tangent-Hyperplane Series, Motion-Control Monograph, Forward-Dynamics Matching, Books Pages |
| Suggested Issue Template | correction                                                                                                               |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                               |
| Size                     | S                                                                                                                        |
| Suggested Assignee       | Low-level agent                                                                                                          |
| Wave                     | 3                                                                                                                        |
| Depends On               | None                                                                                                                     |
| Related                  | `AD-H-01`                                                                                                                |
| Shares Files With        | `AD-H-01`                                                                                                                |
| Owner Decision Needed    | No                                                                                                                       |
| Prior Coverage           | overlaps TS-01 (Still present). New here: two further locations, one of which is the site-wide notation page.            |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                           |

## Locations

- `NOTATION.md` (lines 602-603, 603)
- `articles/tangent-hyperplane-articles/LAYMANS_TERMS_SUMMARY.qmd` (lines 36)
- `articles/tangent-hyperplanes-series/part-1-geometry.qmd` (lines 51)
- `tests/test_issue_5612_tangent_corpus.py` (lines 87)

## Problem

The series defines the instantaneous rate set and says it is a hyperplane "exactly when
`rank G = n − 1`". In Part 1, `n` was introduced 25 lines earlier as the ambient dimension of
`M ⊂ ℝⁿ` with `p` constraints, so `dim T_xM = n − p`. In `NOTATION.md` and the lay summary `n` is not
defined at all in that passage.

## Evidence

`articles/tangent-hyperplanes-series/part-1-geometry.qmd:51`:

> It is a **hyperplane in $T_x\mathcal M$** exactly when $\operatorname{rank}G=n-1$.

`NOTATION.md:602-603`:

> It is a **hyperplane in $T_x\mathcal M$** exactly when $\operatorname{rank}G(x,t)=n-1$.

`articles/tangent-hyperplane-articles/LAYMANS_TERMS_SUMMARY.qmd:36`:

> which is a hyperplane only when $\operatorname{rank}G=n-1$

## Why It Is Wrong

A hyperplane of `T_xM` has codimension one, so the criterion is `rank G = dim T_xM − 1`. With the
ambient `n` of Part 1 that is `n − p − 1`. Example: a 2-sphere in ℝ³ has a two-dimensional tangent
plane; a rank-one `G` gives a hyperplane (a line), but `n − 1 = 2` would demand the whole plane. The
mechanical example that follows in Part 1 (`dim T_xM = 2d`) is already correct.

## Impact

The title concept of the series is defined with an ambiguous symbol on the page that every other part
and the notation guide point to. `NOTATION.md` is included verbatim in `pages/notation.qmd`.

## Fix Specification

1. In all three locations replace `n-1` with `\dim T_x\mathcal M-1`:
   - `part-1-geometry.qmd:51`: `exactly when $\operatorname{rank}G=\dim T_x\mathcal M-1$`.
   - `NOTATION.md:603`: `exactly when $\operatorname{rank}G(x,t)=\dim T_x\mathcal M-1$`.
   - `LAYMANS_TERMS_SUMMARY.qmd:36`: `only when $\operatorname{rank}G=\dim T_x\mathcal M-1$`.
2. Keep the phrase `hyperplane in $T_x\mathcal M$` unchanged in Part 1;
   `tests/test_issue_5612_tangent_corpus.py:87` asserts it.
3. All three files are bound by `data/trust/*.json`; run
   `python3 -m scripts.regenerate_claim_audit_evidence` and commit.

## Tests to Add

`tests/test_issue_5612_tangent_corpus.py::test_hyperplane_criterion_uses_tangent_space_dimension`: for
each of the three files assert `\dim T_x\mathcal M-1` is present and neither `}G=n-1` nor
`G(x,t)=n-1` is present.

## Acceptance Criteria

- [ ] No occurrence of `rank G = n − 1` for the rate-set criterion remains in the three files.
- [ ] New test and existing corpus tests pass.

## Size and Dependencies

S. Same file as AD-H-01 for Part 1.

---

## Merged Report AD-M-44: Write the Hyperplane Criterion With the Dimension of the Tangent Space

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-44)

The criterion for the rate set to be a hyperplane of T_xM is written rank G = n − 1 without saying that n is
dim M. The article introduces M as a constraint level set in an ambient space, where n is the ambient dimension.

### Evidence (AD-M-44)

`part-1-geometry.qmd:51`: "It is a **hyperplane in $T_x\mathcal M$** exactly when $\operatorname{rank}G=n-1$."
`NOTATION.md:602-603` repeats it. Counterexample: on S² ⊂ R³ the tangent space has dimension 2, so a hyperplane in
it needs rank 1, not 3 − 1 = 2.

### Fix Specification (AD-M-44)

1. In both files write "exactly when $\operatorname{rank}G(x,t)=\dim T_x\mathcal M-1$ (that is, $n-1$ when $\mathcal M$ is an open subset of $\mathbb R^n$)".
2. Leave the mechanical-state example (dim T_xM = 2d, only d = 1 gives a hyperplane) unchanged; it already uses the right dimension.
3. `NOTATION.md` is ledger-bound: run `python3 -m scripts.regenerate_claim_audit_evidence`.

### Tests to Add (AD-M-44)

- `tests/test_tangent_hyperplane_criterion.py` (`content_lint`): both files contain `\dim T_x\mathcal M-1`.

### Acceptance Criteria (AD-M-44)

- [ ] Both statements use dim T_xM.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
