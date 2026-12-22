# AD-B-09: Use the Arguments in `scalar_gradient_example`

| Field                    | Value                                                                                               |
| ------------------------ | --------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-B-09`                                                                                           |
| Severity                 | Low                                                                                                 |
| Category                 | implementation-bug                                                                                  |
| Auditor Confidence       | Confirmed-Reproduced                                                                                |
| Independent Verification | Not independently re-verified                                                                       |
| Domain                   | [AD-B](../domains/AD-B.md) — Mathematical Tool Modules, Figure Generators, Notebooks and Benchmarks |
| Suggested Issue Template | Bug report                                                                                          |
| Suggested Labels         | `bug`                                                                                               |
| Size                     | S                                                                                                   |
| Suggested Assignee       | Low-level agent                                                                                     |
| Wave                     | 3                                                                                                   |
| Depends On               | None                                                                                                |
| Related                  | None                                                                                                |
| Shares Files With        | `AD-H-04`                                                                                           |
| Owner Decision Needed    | No                                                                                                  |
| Prior Coverage           | Not covered.                                                                                        |
| Baseline Commit          | `d3e1c0dd8822`                                                                                      |

## Locations

- `scripts/reproduce_fdm_worked_examples.py` (lines 34)
- `src/tools/fdm_worked_examples.py` (lines 35-54)
- `tests/test_fdm_worked_examples.py` (lines 17)

## Problem

The function accepts `x0`, `u0`, `u1` but computes `x2` and both gradients from a closed form valid only when all three equal 1.

## Evidence

```python
    closed_form_x2 = a**2 + a * b + b
    grad_a = (closed_form_x2 - y2) * (2.0 * a + b)
    grad_b = (closed_form_x2 - y2) * (a + 1.0)
```

```
{}          returned x2=0.8500 rollout=0.8500 grad_a=-1.6100 grad_b=-1.7250 | correct grad_a=-1.6100 grad_b=-1.7250
{'x0': 2.0} returned x2=0.8500 rollout=1.1000 grad_a=-1.6100 grad_b=-1.7250 | correct grad_a=-2.1600 grad_b=-1.3500
{'u1': 0.0} returned x2=0.8500 rollout=0.4500 grad_a=-1.6100 grad_b=-1.7250 | correct grad_a=-2.1700 grad_b=-0.7750
```

Refutation attempt: every caller (`scripts/reproduce_fdm_worked_examples.py:34`, `:45`; `tests/test_fdm_worked_examples.py:17`, `:24`) uses the defaults, so no published number is affected.

## Why It Is Wrong

`x₂ = a(a x₀ + b u₀) + b u₁`, so `∂x₂/∂a = 2a x₀ + b u₀` and `∂x₂/∂b = a u₀ + u₁`.

## Impact

Latent. A reader who varies the inputs gets a rollout that disagrees with the reported state and gradients.

## Fix Specification

1. Set `closed_form_x2 = a * a * x0 + a * b * u0 + b * u1`.
2. Set `grad_a = (closed_form_x2 - y2) * (2.0 * a * x0 + b * u0)` and `grad_b = (closed_form_x2 - y2) * (a * u0 + u1)`.

## Tests to Add

- For three non-default input sets, assert `x2 == rollout_x2` and both gradients against central differences of `0.5 * (x2 − y2)²` to 1e-7.

## Acceptance Criteria

- [ ] `x2` equals `rollout_x2` for arbitrary finite inputs.
- [ ] Default-argument outputs are unchanged (0.85, −1.61, −1.725).

## Size and Dependencies

S. Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
