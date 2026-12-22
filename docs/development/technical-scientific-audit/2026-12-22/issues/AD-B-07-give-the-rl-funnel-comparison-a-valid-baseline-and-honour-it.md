# AD-B-07: Give the RL-Funnel Comparison a Valid Baseline and Honour Its Control Limit

| Field                    | Value                                                                                                                      |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-B-07`                                                                                                                  |
| Severity                 | Medium                                                                                                                     |
| Category                 | validation-gap                                                                                                             |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                       |
| Independent Verification | Not independently re-verified                                                                                              |
| Domain                   | [AD-B](../domains/AD-B.md) — Mathematical Tool Modules, Figure Generators, Notebooks and Benchmarks                        |
| Suggested Issue Template | Bug report                                                                                                                 |
| Suggested Labels         | `bug`                                                                                                                      |
| Size                     | S                                                                                                                          |
| Suggested Assignee       | Low-level agent                                                                                                            |
| Wave                     | 2                                                                                                                          |
| Depends On               | None                                                                                                                       |
| Related                  | None                                                                                                                       |
| Shares Files With        | None                                                                                                                       |
| Owner Decision Needed    | No                                                                                                                         |
| Prior Coverage           | F-AD-023 and F-AD-030 concern this module's mass placement and integrator tolerance; the comparison design is not covered. |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                             |

## Locations

- `.benchmarks/bench_basic.py` (lines 3-7)
- `src/affine_control/dynamics.py` (lines 212)
- `src/affine_control/series_elastic_demo.py` (lines 113-115)
- `src/tools/rl_funnel_benchmark.py` (lines 32, 358)
- `src/tools/rl_funnel_dynamics.py` (lines 117-123, 22)
- `src/tools/rl_funnel_simulation.py` (lines 48-49)
- `src/tools/rl_funnel_support.py` (lines 108-112, 42-57, 43)

## Problem

`run_comparison` scores a "Setpoint LQR" and a tracking LQR by distance from the reference trajectory and prints the percentage by which tracking "outperforms" setpoint control. The setpoint controller is told to hold the reference's final state, which has large non-zero velocities and is not an equilibrium, from time zero. Separately, the `control_limit` argument (and `--control-limit` flag) is never passed to the simulation, and control effort is computed from the unclipped command.

## Evidence

```python
    x0_perturbed = x0_nominal + perturbation_scale * rng.standard_normal(4)
    return x0_perturbed, t_ref, x_ref, x_ref[:, -1]
```

`../evidence/AD-B/check_rl_funnel.py.txt` and `../evidence/AD-B/check_rl_funnel2.py.txt`:

```
Setpoint LQR                   tracking_error=11.13021 control_effort=88.344
Trajectory Tracking (TTCF)     tracking_error=0.04524 control_effort=0.202
Passive (no control)           tracking_error=0.41171 control_effort=0.000
setpoint target x_ref[:, -1] = [-0.2384  0.4311 -2.3505 -6.904 ]  drift at target = [ -2.35  -6.904  34.627 -38.78 ]
control_limit=1.0 -> [('Setpoint LQR', 11.13021, 88.344), ('Trajectory Tracking (TTCF)', 0.04524, 0.202)]
improvement line: ['TTCF tracking improvement over setpoint: 99.6%', 'Trajectory tracking cost functional outperforms setpoint control.']
```

Refutation attempt: I checked whether saturation makes the effort metric wrong in the default run; the largest command is 18.7 N·m against a 50 N·m limit, so the default numbers are unaffected by that defect. It matters only once the limit is honoured.

## Why It Is Wrong

An LQR gain from a linearisation about a state with `f(x*) ≠ 0`, applied as `u = −K(x − x*)` with no feedforward, does not regulate to `x*`; and a state with velocities of −2.35 and −6.90 rad/s cannot be held. The baseline is 27 times worse than no control, so the 99.6% figure measures the baseline's construction. Scoring both controllers on the tracking controller's own objective makes the ordering predetermined. Setting `control_limit=1.0` leaves every number unchanged, so the parameter is dead.

## Impact

`docs/benchmarking.md` presents this as the control-algorithm benchmark. No article cites the percentage, which limits the damage to anyone running the CLI.

## Fix Specification

1. Change the setpoint target to a true equilibrium: `x_target = np.array([x_ref[0, -1], x_ref[1, -1], 0.0, 0.0])` with feedforward `u_ff` solving `f(x_target) + B(x_target) u_ff = 0` for the acceleration rows, and apply `u = u_ff − K(x − x_target)`; linearise about `(x_target, u_ff)`.
2. Report two metrics for every controller: mean squared tracking error and terminal state error `‖x(T) − x_ref(T)‖²`. State in `format_results` which metric each controller was designed for.
3. Remove the unconditional "outperforms" sentence; print both metrics and the passive row without a verdict.
4. Pass the limit through: in `run_comparison`, call `run_benchmark(..., control_limits=(-control_limit, control_limit))`.
5. In `_compute_tracking_metrics` (both copies, or delete the duplicate in `rl_funnel_benchmark.py` and import from `rl_funnel_simulation.py`), clip `u_all` to the same limits before computing effort.

## Tests to Add

- With `control_limit=1.0` the tracking error differs from the default run and `max|u_applied| <= 1.0`.
- The setpoint controller's terminal error is smaller than the passive run's terminal error (it now regulates).
- `f(x_target) + B u_ff` has zero acceleration rows to 1e-10.

## Acceptance Criteria

- [ ] No controller in the comparison performs worse on its own design metric than the passive run.
- [ ] `--control-limit` changes the simulated trajectory.
- [ ] Reported effort equals the applied (clipped) effort.

## Size and Dependencies

S–M. Coordinate with whoever resolves F-AD-023 and F-AD-030 in the same files.

## Merged Report AD-M-32: Give the End-Mass Double Pendulum Its Own Name

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-32)

Two functions called `double_pendulum_mass_matrix` implement different physics: point masses at mid-link and point
masses at link ends. Neither mentions the other.

### Evidence (AD-M-32)

`../evidence/AD-M/check_part3.py.txt`, q = (0.3, −0.2) rad, m = 1 kg, L = 0.5 m for both links:

```text
rl_funnel_support (end masses)   [[0.5000, 0.2194], [0.2194, 0.2500]]
dynamics          (mid-link)     [[0.3125, 0.1097], [0.1097, 0.0625]]
```

`rl_funnel_support.py:43` docstring: "Return the benchmark mass matrix for the two-link pendulum."

### Fix Specification (AD-M-32)

1. Rename the function in `rl_funnel_support.py` to `end_mass_double_pendulum_mass_matrix`; update the two importers and the `__all__` lists.
2. Keep a deprecated alias for one release that emits `DeprecationWarning`; update `.benchmarks/bench_basic.py:3-7,26`, which imports it through `rl_funnel_dynamics`.
3. State the mass placement in both docstrings and cross-reference the other function.
4. Do not merge the functions and do not change either matrix.

### Tests to Add (AD-M-32)

- `tests/test_double_pendulum_mass_placement.py::test_models_differ_by_design`: at the state above the two results equal the printed values to 1e-4 and differ.
- `::test_each_matrix_matches_its_jacobian_assembly`: assemble Σ mᵢ JᵢᵀJᵢ from the position Jacobians of the masses, once with each mass at half its own link and once at the link end; each function matches its own placement to 1e-12.

### Acceptance Criteria (AD-M-32)

- [ ] No two public functions in `src/` share the name `double_pendulum_mass_matrix`.
- [ ] RL-funnel results are bitwise unchanged.

## Merged Report AD-M-47: Set Integrator Tolerances for the RL-Funnel Reference Trajectory

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-47)

The "reference" trajectory uses SciPy's default RK45 tolerances (relative 1e-3). Accuracy comes only from
`max_step=dt`, so it depends on the caller's output step.

### Evidence (AD-M-47)

`rl_funnel_dynamics.py:117-123`: `solve_ivp(double_pendulum_drift, t_span, x0, max_step=dt, dense_output=True)`.
`../evidence/AD-M/check_ref_traj.py.txt`, maximum state error against DOP853 at rtol 1e-13:

```text
T = 2 s,  dt 0.01: current 9.06e-07   DOP853 1e-10/1e-12: 1.61e-11
T = 5 s,  dt 0.01: current 4.42e-06   1.87e-10
T = 10 s, dt 0.01: current 7.39e-05   1.18e-08
T = 5 s,  dt 0.05: current 4.87e-03
```

### Fix Specification (AD-M-47)

1. Pass `method="DOP853", rtol=1e-10, atol=1e-12`, as `src/affine_control/series_elastic_demo.py:113-115` does. Keep `max_step=dt` and `dense_output=True`.
2. Raise `RuntimeError` when `sol.success` is false.
3. Regenerate any stored RL-funnel output and state the largest change in the PR body (expected below 1e-4).

### Tests to Add (AD-M-47)

- `tests/test_rl_funnel_reference_accuracy.py::test_reference_is_step_independent`: runs with dt 0.01 and 0.05 over 5 s agree to 1e-8 at common times; it fails today (4.9e-3).

### Acceptance Criteria (AD-M-47)

- [ ] The test passes and the published RL-funnel table is unchanged at its printed precision.

## Reproduction Scripts

- [`check_rl_funnel.py.txt`](../evidence/AD-B/check_rl_funnel.py.txt)
- [`check_rl_funnel2.py.txt`](../evidence/AD-B/check_rl_funnel2.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
