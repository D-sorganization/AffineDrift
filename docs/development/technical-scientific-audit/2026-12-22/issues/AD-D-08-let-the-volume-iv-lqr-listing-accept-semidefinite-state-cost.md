# AD-D-08: Let the Volume IV LQR Listing Accept Semidefinite State Costs

| Field                    | Value                                                                 |
| ------------------------ | --------------------------------------------------------------------- |
| Audit ID                 | `AD-D-08`                                                             |
| Severity                 | Low                                                                   |
| Category                 | numerical-method                                                      |
| Auditor Confidence       | Confirmed-Reproduced                                                  |
| Independent Verification | Not independently re-verified                                         |
| Domain                   | [AD-D](../domains/AD-D.md) — "The Geometry of Motion", Volumes I to V |
| Suggested Issue Template | Bug report                                                            |
| Suggested Labels         | `bug`                                                                 |
| Size                     | XS                                                                    |
| Suggested Assignee       | Low-level agent                                                       |
| Wave                     | 3                                                                     |
| Depends On               | None                                                                  |
| Related                  | `AD-D-03`                                                             |
| Shares Files With        | None                                                                  |
| Owner Decision Needed    | No                                                                    |
| Prior Coverage           | New                                                                   |
| Baseline Commit          | `d3e1c0dd8822`                                                        |

## Locations

- `articles/The_Geometry_of_Motion/Volume_IV/chapters/ch10_computational_models.tex` (lines 112-120, 118-120)
- `tests/test_computational_lqr_listings.py` (lines 252-259)

## Problem

The book's LQR listing promises to accept a positive-semidefinite state cost `Q`. Its check allows no rounding error, so it rejects most costs of the usual form `Q = CᵀC`.

## Evidence

```python
    if not np.allclose(matrix, matrix.T, rtol=0, atol=1e-12):
        raise ValueError("Cost matrices must be symmetric")
    eigenvalues = np.linalg.eigvalsh(matrix)
    if np.any(eigenvalues < 0) or (strict and np.any(eigenvalues <= 0)):
        raise ValueError("Invalid cost definiteness")
```

W/repro_lqr_listing_psd.py runs the published listing. With `C = [1, 1/3]`, `Q = CᵀC` is rejected as "Invalid cost definiteness" because its smallest computed eigenvalue is −1.39e-17. For random `C` with one row, the listing rejects 29.3 % of the costs for two states, 88.8 % for three, 98.7 % for four and 100 % for six.

## Why It Is Wrong

A rank-deficient `Q` has exact zero eigenvalues. `eigvalsh` returns them with an error of about `eps·‖Q‖`, of either sign. Testing `< 0` exactly turns that sign into a coin toss per zero eigenvalue. The symmetry test two lines earlier does allow for rounding.

## Impact

A reader who penalizes one output, the most common way to write `Q`, gets an error saying that a valid cost is invalid. The worked examples in the chapter use diagonal costs and are not affected.

## Fix Specification

1. In `ch10_computational_models.tex:118-120`, replace the last three lines of the listing above with:

   ```python
       eigenvalues = np.linalg.eigvalsh(matrix)
       tolerance = size * np.finfo(float).eps * np.max(np.abs(eigenvalues))
       if np.any(eigenvalues < -tolerance) or (
           strict and np.any(eigenvalues <= tolerance)
       ):
           raise ValueError("Invalid cost definiteness")
   ```

2. Add one sentence after the listing: "The definiteness test allows eigenvalue rounding of order machine precision times the largest eigenvalue; a cost that is indefinite beyond that is rejected."
3. Volume IV has no `.qmd` twin, so nothing else changes. Add a change fragment.

With this tolerance the rejected share is zero for 2, 3, 4, 6 and 10 states (W/fix_lqr_doubling.py). `diag(1, −1e-9)` is still rejected, a zero `Q` is accepted, and a zero `R` is rejected.

## Tests to Add

In `tests/test_computational_lqr_listings.py`:

- `test_rank_deficient_output_cost_is_accepted`: `Q = CᵀC` for `C = [1, 1/3]`, and for 200 seeded random rows with 2, 4 and 6 states, passes `check_weight(Q, n, strict=False)`.
- `test_slightly_indefinite_cost_is_rejected`: `diag(1, −1e-9)` raises.

## Acceptance Criteria

- [ ] The listing accepts `Q = CᵀC` for every case in the new test.
- [ ] The existing rejection tests for indefinite `Q` and singular `R` still pass.

## Size and Dependencies

XS. Land it before the PDF rebuild in AD-D-03.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
