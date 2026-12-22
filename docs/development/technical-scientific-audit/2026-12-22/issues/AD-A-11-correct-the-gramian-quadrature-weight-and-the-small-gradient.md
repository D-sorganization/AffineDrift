# AD-A-11: Correct the Gramian Quadrature Weight and the Small-Gradient Reachable Interval

| Field                    | Value                                                 |
| ------------------------ | ----------------------------------------------------- |
| Audit ID                 | `AD-A-11`                                             |
| Severity                 | Low                                                   |
| Category                 | numerical-method                                      |
| Auditor Confidence       | Confirmed-Reproduced                                  |
| Independent Verification | Not independently re-verified                         |
| Domain                   | [AD-A](../domains/AD-A.md) — Python Scientific Kernel |
| Suggested Issue Template | Bug report                                            |
| Suggested Labels         | `bug`                                                 |
| Size                     | S                                                     |
| Suggested Assignee       | Low-level agent                                       |
| Wave                     | 3                                                     |
| Depends On               | None                                                  |
| Related                  | None                                                  |
| Shares Files With        | None                                                  |
| Owner Decision Needed    | No                                                    |
| Prior Coverage           | none                                                  |
| Baseline Commit          | `d3e1c0dd8822`                                        |

## Locations

- `src/affine_control/reachability.py` (lines 289-294, 85, 99)

## Problem

Two small numerical errors. The controllability Gramian sums 32 samples including both ends, each with full weight, but divides by 31 intervals. The interval function, documented as exact, computes `(exp(aT) − 1)/a` directly, which loses all precision for very small `a`.

## Evidence

`src/affine_control/reachability.py:99`:

```python
    input_factor = (transition - 1.0) / system.drift_gradient
```

`../evidence/AD-A/reach_checks.py.txt`:

```text
 a= 1.0e-12  code radius=1.000088900582341  exact=1.0000000000005  rel.err=+8.890e-05
 a= 1.0e-15  code radius=1.1102230246251565  exact=1.0000000000000007  rel.err=+1.102e-01
 a= 1.0e-16  code radius=0  exact=1  rel.err=-1.000e+00
 code W = 2.064516129032258  exact = 2.0  ratio = 1.032258064516129 (= 32/31 = 1.032258064516129 )
  code/exact elementwise = [[1.0489, 1.0323], [1.0323, 1.0323]]  cond code=18.1472 exact=19.2815 trap=19.2426
```

## Why It Is Wrong

A constant integrand over a horizon `H` must integrate to `H`; the code gives `32H/31`. The error makes the condition number look better than it is (18.1 against 19.3), so the guard is not conservative. For the interval, `expm1` exists for exactly this case.

## Impact

Small. The Gramian guard is called only from tests, and the interval fails only for drift gradients below about 1e-12. The condition number also depends on units (18.1 in metres, 1.29e6 in millimetres), so `kappa_max` means nothing unless the state scaling is stated.

## Fix Specification

1. Replace line 99 with `input_factor = expm1(a·T)/a`, imported from `math`.
2. Compute the Gramian with Van Loan's block-exponential method, or give the two end samples half weight.
3. State in the guard's docstring that the condition number depends on state units and that the caller must scale the state.
4. Do **not** only increase `_GRAMIAN_SAMPLES`; that shrinks the error without removing it.

## Tests to Add

In a new `tests/test_affine_control/test_reachability_numerics.py`:

- `test_constant_integrand_gramian`: `A = 0`, `B = 1`, `H = 2` → 2.0 (abs 1e-12).
- `test_double_integrator_gramian`: `H = 1` → `[[1/3, 1/2], [1/2, 1]]` (abs 1e-3 for the trapezoid, 1e-12 for Van Loan).
- `test_interval_is_continuous_at_zero_gradient`: `a = 1e-16`, bound 1, horizon 1 → half-width 1.0 (rel 1e-12).

## Acceptance Criteria

- [ ] The three tests pass.

## Size and Dependencies

S. None.

## Reproduction Scripts

- [`reach_checks.py.txt`](../evidence/AD-A/reach_checks.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
