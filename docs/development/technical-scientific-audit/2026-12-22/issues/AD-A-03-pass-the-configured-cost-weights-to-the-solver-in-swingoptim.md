# AD-A-03: Pass the Configured Cost Weights to the Solver in `SwingOptimizer`

| Field                    | Value                                                 |
| ------------------------ | ----------------------------------------------------- |
| Audit ID                 | `AD-A-03`                                             |
| Severity                 | Medium                                                |
| Category                 | implementation-bug                                    |
| Auditor Confidence       | Confirmed-Reproduced                                  |
| Independent Verification | Confirmed by independent verifier                     |
| Domain                   | [AD-A](../domains/AD-A.md) — Python Scientific Kernel |
| Suggested Issue Template | Bug report                                            |
| Suggested Labels         | `bug`                                                 |
| Size                     | M                                                     |
| Suggested Assignee       | Low-level agent                                       |
| Wave                     | 2                                                     |
| Depends On               | None                                                  |
| Related                  | `AD-A-08`                                             |
| Shares Files With        | `AD-K-08`, `AD-M-35`                                  |
| Owner Decision Needed    | No                                                    |
| Prior Coverage           | none (F-AD-004, the mock default, is fixed)           |
| Baseline Commit          | `d3e1c0dd8822`                                        |

## Verification Notes (Read First)

Written by the reviewer who tried to refute this finding. Where these notes disagree with the text below, the
notes govern.

Re-run by the audit lead against a direct numerical minimiser of the documented cost. Shipped cost against optimum: 5.35 against 2.72 at control weight 0.01, 1330.9 against 835.9 at 10, and 13273 against 2088 at 100, so the gap grows with the weight. Every run reported `converged=True`. The mechanism was confirmed by reading: the solver call passes no `Q`, `R` or `Q_f`. **Severity lowered from High:** no page or script uses the class; the callers are tests, benchmarks and documentation, although `SPEC.md` lists it as the swing optimisation component.

## Locations

- `scripts/check_critical_module_coverage.py` (lines 71, 71-73)
- `src/affine_control/ddp.py` (lines 55, 7-9, 9)
- `src/affine_control/swing_optimizer.py` (lines 1-7, 119-139, 141-152, 378-385, 384, 399-411, 472-475, 504-506)
- `src/affine_control/swing_types.py` (lines 27-28, 46)
- `src/core/optimizers/__init__.py`
- `src/core/optimizers/ilqr_solver.py` (lines 275-277, 64-68)
- `src/core/optimizers/optimizer_factory.py` (lines 21-30, 21-56)
- `tests/test_affine_control/test_swing_optimizer.py`
- `tests/test_critical_physics_fixes.py`
- `tests/test_medium_wave2.py`
- `tests/test_optimizer_factory.py`

## Problem

`SwingOptimizer` builds `R`, `Q` and `Q_f` from its configuration and uses them only to **score** the trajectory. The solver receives none of them. `ILQRSolver` minimises its own fixed cost, which also penalises joint **positions** and so pulls the swing back towards zero angle. Changing `control_weight` or `terminal_weight` therefore changes the reported cost and nothing else.

Three related defects sit in the same path:

- `final_velocity` is the Euclidean norm of the joint rates in rad/s, but it is logged and documented as clubhead speed in m/s. The target "clubhead velocity" is assigned to every joint rate.
- `converged` means only that the cost stopped changing between calls. A solver that does nothing is reported as converged.
- `except TypeError` retries without `dt`, which hides a `TypeError` raised inside the user's dynamics function.

## Evidence

`src/affine_control/swing_optimizer.py:378-385`:

```python
        solver_kwargs: dict[str, Any] = {
            "f": dynamics_fn,
            "x0": initial_state,
            "xf": x_target,
            "u_init": u_init,
            "eps_residual": cfg.convergence_tol,
            "max_iters": min(5, cfg.max_iterations),
        }
```

`src/core/optimizers/ilqr_solver.py:275-277`:

```python
        Q = np.eye(n_x) * self.state_weight
        R = np.eye(n_u) * self.control_weight
        Q_f = np.eye(n_x) * self.terminal_weight
```

`../evidence/AD-A/swing_opt2.py.txt`, one joint, linear dynamics, against the exact minimiser of the documented cost:

```text
cw=0.01 tw=100.0: SwingOptimizer J=5.3480 v_final=4.8371 converged=True | exact J*=2.7215 v_final=4.9986 | ratio 2.0x
cw=10.0 tw=100.0: SwingOptimizer J=1330.9448 v_final=4.8371 converged=True | exact J*=835.8515 v_final=3.3351 | ratio 1.6x
cw=0.01 tw=1.0: SwingOptimizer J=2.7219 v_final=4.8371 converged=True | exact J*=2.7043 v_final=4.8743 | ratio 1.0x
```

`../evidence/AD-A/swing_opt.py.txt`:

```text
 target state: [ 0.  0.  0. 50. 50. 50.] -> a trajectory that hits the target exactly reports final_velocity = 86.60254037844386
 do-nothing solver: converged=True iterations=2 final_velocity=0.0 cost=2505.000 solver calls=2
```

## Why It Is Wrong

The module documentation (`src/affine_control/swing_optimizer.py:9-15`) states the cost with the configured `Q`, `R` and `Q_f`. For linear dynamics and quadratic cost the minimiser is unique and iLQR should reach it. The result has twice the optimal cost, and does not move when the control weight rises a thousandfold. Clubhead speed is `|J(q) q̇|`, not `|q̇|`.

## Impact

Any weight study done with this class shows no effect of effort or terminal penalty, and labels the result converged. I found no published page that uses it; callers are tests, benchmarks and docs. `SPEC.md:98` lists it as the swing optimisation component.

## Fix Specification

1. Add keyword-only `Q`, `R` and `Q_f` (default `None`) to `ILQRSolver.optimize` and `ilqr_solver_wrapper`. When `None`, keep today's defaults. Validate shape, symmetry, `Q ⪰ 0`, `Q_f ⪰ 0` and `R ≻ 0`.
2. In `_execute_ddp_step`, pass `Q = self._Q · dt`, `R = self._R · dt` and `Q_f = self._Q_f`. The factor `dt` is needed because `compute_trajectory_cost` multiplies running cost by the step and the solver does not. The solver's factor ½ applies to every term and does not change the minimiser.
3. Decide acceptance of these arguments by signature, as `_solver_accepts_dt` does. If a solver does not accept the weights, raise; do not warn and continue. Exempt the explicit mock.
4. Remove the `except TypeError` retry. Use the signature result only.
5. Rename `final_velocity` to `final_joint_rate_norm` (rad/s) and keep the old name as a deprecated alias for one release. Add an optional `clubhead_speed_fn(state) -> float`; report a speed in m/s only when it is supplied. Correct the docstrings at `swing_types.py:27-28` and the log text.
6. Set `converged` only if the solver's own diagnostics report convergence **and** the outer cost has stalled.
7. Do **not** "fix" this by changing the constants in `ILQRSolver.__init__` to match the defaults of the configuration.

## Tests to Add

In `tests/test_affine_control/test_swing_optimizer.py`:

- `test_linear_quadratic_case_reaches_exact_cost`: one joint, `f = [x₁, u]`, 20 steps, `dt = 0.01`, target 5, `x0 = 0`. Expected costs 2.7215 (`control_weight` 0.01, `terminal_weight` 100), 835.8515 (10, 100) and 2.7043 (0.01, 1), each rel 1e-3. Source: closed-form normal equations in `../evidence/AD-A/swing_opt2.py.txt`.
- `test_control_weight_changes_controls`: the first two cases → `max|Δu| > 1`. Shipped value 6.4e-10.
- `test_idle_solver_is_not_converged`: a solver that returns its inputs → `converged is False`.
- `test_dynamics_type_error_propagates`: `f` raises `TypeError("boom")` → that error reaches the caller.

## Acceptance Criteria

- [ ] The three exact costs are reproduced.
- [ ] No quantity in rad/s is labelled m/s.
- [ ] A solver that cannot accept weights is refused.

## Size and Dependencies

M. AD-A-08 documents the same API; update it in the same change or directly after.

## Merged Report AD-M-02: Replace the Mock DDP With the Existing iLQR Solver in SwingOptimizer

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-02)

`SwingOptimizer` advertises that it "find[s] optimal joint torque trajectories that maximize clubhead velocity",
but the only solver it can obtain by itself is `adaptive_timestep_ddp_mock`, which its own module calls a
"non-functional mock". A real iLQR wrapper with the same signature exists and is imported by no production
module. Production code still decides behaviour by sniffing for pytest.

### Evidence (AD-M-02)

`src/affine_control/ddp.py:7-9`:

```text
WARNING: The DDP implementation in this module is a non-functional mock. The backward
pass and Riccati equation solving are not implemented. Results are not mathematically
meaningful. See: docs/assessments/issues/ISSUE_Completist_Critical_DDPMock_2026-01-30.md
```

(the referenced file does not exist). `ddp.py:55`:
`return "PYTEST_CURRENT_TEST" in os.environ or "pytest" in os.environ.get("PYTHONPATH", "")`.
`swing_optimizer.py:119-139`: `if ddp_solver is not None: return ddp_solver, False` … otherwise
`require(config.allow_mock_solver, ...)`, `require(mock_solver_environment_allows_usage(), ...)`,
`return adaptive_timestep_ddp_mock, True`. `swing_optimizer.py:384`: `"max_iters": min(5, cfg.max_iterations),`.
`grep -rn "ilqr_solver_wrapper\|optimizer_factory" src scripts tests` finds only
`src/core/optimizers/__init__.py` (re-export) and `tests/test_optimizer_factory.py`.
`scripts/check_critical_module_coverage.py:71` lists `"src.affine_control.swing_optimizer"` as a critical module.

### Fix Specification (AD-M-02)

1. In `src/affine_control/swing_optimizer.py`, change the solver resolution (lines 118-139) to: `if ddp_solver is not None: return ddp_solver, False`; otherwise import and return `ilqr_solver_wrapper` from `src.core.optimizers.optimizer_factory` with `using_mock=False`.
2. Remove `allow_mock_solver` from `src/affine_control/swing_types.py` (line 46 and its validation at 82-84) with a one-release deprecation: accept the keyword, emit `DeprecationWarning`, ignore it.
3. Delete `_is_running_under_pytest`, `mock_solver_environment_allows_usage` and `MOCK_SOLVER_ENV_VAR` from `src/affine_control/ddp.py`; keep `adaptive_timestep_ddp_mock` importable only from a new `tests/support/mock_ddp.py` if a test still needs a deterministic stand-in. Remove the dangling reference at `ddp.py:9`.
4. Replace `"max_iters": min(5, cfg.max_iterations)` at line 384 with `cfg.max_iterations`; if the outer loop is kept, warm-start it with the previous `u_traj` and document why.
5. Update the module docstring (lines 1-7) to name the solver actually used.
6. Do not weaken or delete the existing iLQR tests; rewrite the mock-specific assertions in `tests/test_affine_control/test_swing_optimizer.py`, `tests/test_medium_wave2.py` and `tests/test_critical_physics_fixes.py` to assert optimizer behaviour.

### Tests to Add (AD-M-02)

- `tests/test_affine_control/test_swing_optimizer_real_solver.py::test_default_solver_is_ilqr`: `SwingOptimizer(config)` built with no solver; assert the resolved callable is `ilqr_solver_wrapper`.
- `::test_double_integrator_reaches_target`: dynamics `x=(p,v)`, `ẋ=(v,u)`, `x0=(0,0)`, `xf=(1,0)`, horizon 1 s, `dt=0.01`; expect terminal error `‖x_T−xf‖ ≤ 1e-2` and cost strictly lower than the zero-control cost. Reference: the minimum-energy solution `u(t)=6−12t` has cost `∫u²dt = 12`; require the returned control cost within 10 % of 12 when `Q=0`, `Q_f` large.
- `::test_no_pytest_environment_sniffing`: `inspect.getsource` of `src.affine_control.ddp` and `swing_optimizer` contains neither `PYTEST_CURRENT_TEST` nor `"pytest" in os.environ`.

### Acceptance Criteria (AD-M-02)

- [ ] `SwingOptimizer` runs with default arguments outside pytest and returns a trajectory that lowers the cost.
- [ ] No `src/` module reads `PYTEST_CURRENT_TEST`.
- [ ] `grep -rn "non-functional mock" src/` returns nothing.
- [ ] The double-integrator test passes with the stated tolerances.
- [ ] Coverage for `src.affine_control.swing_optimizer` in `scripts/check_critical_module_coverage.py` is earned by tests that exercise the real solver.

### Verification Note (AD-M-02)

Same defect as AD-A-03, with the same reach: only tests, benchmarks and documentation use the class. Of the two repairs, prefer the one in this merged report (use the existing iLQR solver), because it also removes the self-described mock.

## Reproduction Scripts

- [`swing_opt.py.txt`](../evidence/AD-A/swing_opt.py.txt)
- [`swing_opt2.py.txt`](../evidence/AD-A/swing_opt2.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
