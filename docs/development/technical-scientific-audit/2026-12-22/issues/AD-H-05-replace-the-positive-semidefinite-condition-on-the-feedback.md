# AD-H-05: Replace the Positive-Semidefinite Condition on the Feedback Gain

| Field                    | Value                                                                                                                    |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------ |
| Audit ID                 | `AD-H-05`                                                                                                                |
| Severity                 | Medium                                                                                                                   |
| Category                 | scientific-accuracy                                                                                                      |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                     |
| Independent Verification | Not independently re-verified                                                                                            |
| Domain                   | [AD-H](../domains/AD-H.md) — Tangent-Hyperplane Series, Motion-Control Monograph, Forward-Dynamics Matching, Books Pages |
| Suggested Issue Template | correction                                                                                                               |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                               |
| Size                     | S                                                                                                                        |
| Suggested Assignee       | Low-level agent                                                                                                          |
| Wave                     | 2                                                                                                                        |
| Depends On               | None                                                                                                                     |
| Related                  | `AD-H-02`                                                                                                                |
| Shares Files With        | `AD-H-02`, `AD-H-03`, `AD-H-04`, `AD-H-08`                                                                               |
| Owner Decision Needed    | No                                                                                                                       |
| Prior Coverage           | overlaps FDM-01 (Still present). New here: current status, re-run, replacement text.                                     |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                           |

## Locations

- `articles/forward_dynamics_matching/22_learning_tracking.qmd` (lines 17)
- `articles/forward_dynamics_matching/source_manifest.json`

## Problem

The feedback law is qualified by `K_t ⪰ 0` "in the stabilizing sense". A state-feedback gain is an
`m × n` matrix with no semidefinite ordering, and a positive gain is neither necessary nor sufficient
for stability.

## Evidence

`articles/forward_dynamics_matching/22_learning_tracking.qmd:17`:

> often with feedforward plus feedback, $u_t=\bar u_t-K_t(x_t-\bar x_t)$ with $K_t\succeq 0$ in the stabilizing sense.

`../evidence/AD-H/prior_recheck.py.txt`:

```text
FDM-01 discrete A_d=2,B_d=1,K=0.5 (K>0): closed-loop multiplier = 1.5  | double integrator K=[1,sqrt3] (1x2, no PSD order): poles = [-0.8660254+0.5j -0.8660254-0.5j]
```

## Why It Is Wrong

For the chapter's discrete model `x_{t+1} = A_d x_t + B_d u_t`, the error obeys
`e_{t+1} = (A_d − B_d K) e_t`. Stability is a property of `A_d − B_d K` (spectral radius below one for
a time-invariant model), not of the sign of `K`. `K = 0.5 > 0` with `A_d = 2`, `B_d = 1` is unstable;
`K = [1, √3]` stabilises the double integrator and is not square.

## Impact

Misleads readers about what must be verified before feedback is used in a tracking study; the chapter
elsewhere relies on feedback being "stabilizing". Expository only.

## Fix Specification

1. Replace `with $K_t\succeq 0$ in the stabilizing sense` by:

   ```markdown
   with $K_t\in\mathbb R^{m\times n}$ chosen so that the closed-loop linearization is stable: for a
   time-invariant discrete model, $\rho(A_d-B_dK)<1$; along a trajectory, bounded closed-loop
   transition matrices over the horizon. The sign of $K_t$ is not a stability test
   ```

2. Update the chapter digest in `source_manifest.json`; regenerate claim-audit evidence.

## Tests to Add

`tests/test_fdm_content_guards_5608.py::test_tracking_chapter_states_closed_loop_stability_condition`:
assert `K_t\succeq 0` is absent from chapter 22 and `\rho(A_d-B_dK)<1` is present.

## Acceptance Criteria

- [ ] No semidefinite condition on a feedback gain remains in chapter 22.
- [ ] New test passes; manifest test passes.

## Size and Dependencies

S. See AD-H-02 for ordering.

---

## Merged Report AD-M-16: Replace the Positive-Semidefinite Condition on the Feedback Gain

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-16)

The page characterises a stabilising feedback gain as K_t ⪰ 0. A gain is an m×n matrix; the condition is not
defined for m ≠ n and does not imply stability where it is defined.

### Evidence (AD-M-16)

`22_learning_tracking.qmd:17`: "$u_t=\bar u_t-K_t(x_t-\bar x_t)$ with $K_t\succeq 0$ in the stabilizing sense".
`../evidence/AD-M/repro_1202_batch.py.txt`: double integrator with K = [1, √3] (1×2, so semidefiniteness is undefined) has poles
−0.866 ± 0.5i, stable. Scalar ẋ = 2x + u with K = 1 > 0 has pole +1, unstable. Scalar x⁺ = 2x + u with K = 0.5 > 0
has multiplier 1.5, unstable.

### Fix Specification (AD-M-16)

1. Replace "with $K_t\succeq 0$ in the stabilizing sense" with "where $K_t\in\mathbb R^{m\times n}$ is chosen so that the closed loop is stable: for a time-invariant linearization the spectral radius of $A-BK$ is below one; for a time-varying tracking problem a cost-to-go or Lyapunov function decreases along the error dynamics".
2. Update the chapter digest in `articles/forward_dynamics_matching/source_manifest.json`.
3. Do not alter the preview-control discussion that follows.

### Tests to Add (AD-M-16)

- `tests/test_fdm_content_guards_5608.py::test_feedback_gain_not_called_semidefinite`: chapter 22 does not contain `K_t\succeq 0`.
- `tests/test_fdm_worked_examples.py::test_positive_gain_is_not_sufficient`: multiplier 2 − 0.5 = 1.5 > 1; the double-integrator poles have negative real part.

### Acceptance Criteria (AD-M-16)

- [ ] No page states a definiteness condition on a non-square gain.
- [ ] The replacement names the closed-loop condition and the gain's dimensions.

## Reproduction Scripts

- [`prior_recheck.py.txt`](../evidence/AD-H/prior_recheck.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
