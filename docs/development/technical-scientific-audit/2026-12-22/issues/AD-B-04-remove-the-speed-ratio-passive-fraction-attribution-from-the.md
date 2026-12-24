# AD-B-04: Remove the Speed-Ratio "Passive Fraction" Attribution From the Chapter 7 Notebook

| Field                    | Value                                                                                                                                                    |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-B-04`                                                                                                                                                |
| Severity                 | Medium                                                                                                                                                   |
| Category                 | scientific-accuracy                                                                                                                                      |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                                                     |
| Independent Verification | Not independently re-verified                                                                                                                            |
| Domain                   | [AD-B](../domains/AD-B.md) — Mathematical Tool Modules, Figure Generators, Notebooks and Benchmarks                                                      |
| Suggested Issue Template | correction                                                                                                                                               |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                                                               |
| Size                     | S                                                                                                                                                        |
| Suggested Assignee       | Low-level agent                                                                                                                                          |
| Wave                     | 2                                                                                                                                                        |
| Depends On               | None                                                                                                                                                     |
| Related                  | None                                                                                                                                                     |
| Shares Files With        | `AD-B-01`, `AD-B-05`, `AD-D-03`, `AD-E-01`, `AD-M-07`                                                                                                    |
| Owner Decision Needed    | No                                                                                                                                                       |
| Prior Coverage           | Not covered (notebooks were outside both prior reviews). Related policy: the model-ladder phrases in `data/core_theory/figure_provenance_manifest.json`. |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                                           |

## Locations

- `books/tangent-space-methods.qmd` (lines 130-131)
- `notebooks/geometry_of_motion/vol1_ch7_counterfactual_analysis.ipynb` (lines 206-214)

## Problem

The notebook divides the zero-torque terminal clubhead speed by the driven terminal speed and reports the quotient as a "Passive Dynamics Fraction". Its conclusions then contradict its own output, assert something the code never checks, and enforce a non-theorem with an `assert`.

## Evidence

```python
passive_percentage = (v_ztcf / v_base) * 100.0
...
print(f"Passive Dynamics Fraction: {passive_percentage:.1f}%")
assert v_base > v_ztcf, "Active torque must produce higher clubhead speed than ZTCF!"
```

Summary cell: "Passive dynamics accounts for a substantial fraction of delivered velocity. The Christoffel Coriolis implementation eliminates non-physical energy drift. Causal attribution separates torque contribution from inertial propagation."

`../evidence/AD-B/nb_exec.py.txt` output: `Baseline Terminal: 25.06 m/s`, `ZTCF Terminal: 2.45 m/s`, `Passive Dynamics Fraction: 9.8%`. Refutation attempt: I looked for an energy check that would support the second bullet; the notebook tests only skew-symmetry of `Ṁ − 2C` at one state and never evaluates energy along a trajectory.

## Why It Is Wrong

Two trajectories from the same initial state under different inputs visit different states; the ratio of their terminal speeds is not a share of one trajectory's speed attributable to "passive dynamics". The site's own articles say so: `articles/zero-torque-counterfactual.qmd:289` ("must not be read as calibrated golfer percentages") and the model-ladder rule that requires "instantaneous share of acceleration" in place of "passive dynamics supply". The printed 9.8% is also not "a substantial fraction". `v_base > v_ztcf` is false for braking torques, so it is an example-specific outcome, not a law.

## Impact

A flagship Colab notebook teaches the trajectory-level attribution that the articles were rewritten to retract, and states a conclusion its own numbers do not support.

## Fix Specification

1. Delete `passive_percentage` and the "Passive Dynamics Fraction" print; report the two terminal speeds and their difference, labelled "for this model, torque record and 0.20 s horizon".
2. Replace the `assert v_base > v_ztcf` with `assert v_base != v_ztcf` or remove it; keep `assert v_ztcf > 0.0` only if reworded as a property of this example.
3. Add an instantaneous split at the initial state: `M⁻¹τ` and `−M⁻¹(Cq̇ + ∇V)`, printed side by side, with the sentence that this split is exact at a fixed state and not additive over the trajectory.
4. Add an energy check for the zero-torque branch: total energy at `t = 0` and `t = 0.20 s` using `grad_potential`'s potential; assert relative drift below 1e-6. Only then keep the second summary bullet, reworded to "energy drift on the zero-torque branch is below 1e-6 at 200 RK4 steps".
5. Rewrite summary bullets 1 and 3 to describe what was computed; remove `passive_fraction_percent` from the summary dictionary.

## Tests to Add

- In `tests/test_stub_notebooks.py`: assert that no priority notebook source contains "Passive Dynamics Fraction" or "passive_fraction".
- A test that executes the notebook and checks the energy-drift assertion is present and passes.

## Acceptance Criteria

- [ ] No speed-ratio percentage is printed or stored.
- [ ] Every summary bullet corresponds to a quantity computed and asserted in the notebook.
- [ ] The notebook still executes top to bottom in CI.

## Size and Dependencies

S. Independent.

## Reproduction Scripts

- [`nb_exec.py.txt`](../evidence/AD-B/nb_exec.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
