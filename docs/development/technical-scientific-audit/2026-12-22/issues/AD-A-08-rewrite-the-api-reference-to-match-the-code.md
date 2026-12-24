# AD-A-08: Rewrite the API Reference to Match the Code

| Field                    | Value                                                    |
| ------------------------ | -------------------------------------------------------- |
| Audit ID                 | `AD-A-08`                                                |
| Severity                 | Medium                                                   |
| Category                 | docs-vs-code                                             |
| Auditor Confidence       | Confirmed-Reproduced                                     |
| Independent Verification | Not independently re-verified                            |
| Domain                   | [AD-A](../domains/AD-A.md) — Python Scientific Kernel    |
| Suggested Issue Template | Bug report                                               |
| Suggested Labels         | `bug`                                                    |
| Size                     | M                                                        |
| Suggested Assignee       | Low-level agent                                          |
| Wave                     | 2                                                        |
| Depends On               | `AD-A-03`                                                |
| Related                  | None                                                     |
| Shares Files With        | None                                                     |
| Owner Decision Needed    | No                                                       |
| Prior Coverage           | none; the page says automation is tracked as issue #3052 |
| Baseline Commit          | `d3e1c0dd8822`                                           |

## Locations

- `README.md` (lines 157)
- `docs/api-reference.md` (lines 120, 13-23, 161, 185-200, 209-210, 343-400, 83-84, 97)
- `src/affine_control/ddp.py` (lines 41)
- `src/affine_control/swing_types.py` (lines 107)
- `src/core/constants.py` (lines 108, 62, 85-88)

## Problem

The README calls this page "the public API of the modules under `src/`". Eleven of the twenty names I checked cannot be imported from the module the page names. Nine of those do not exist anywhere in `src/`; `SwingOptimizer` and `SwingOptimizationConfig` exist, but only in submodules. The page also gives wrong constants, environment variables that do nothing, and the wrong meaning for the dynamics function.

## Evidence

`docs/api-reference.md:97`:

```text
            dynamics_fn: Discrete-time dynamics function f(x, u) -> x_next.
```

`../evidence/AD-A/api_ref_check.py.txt` (excerpt):

```text
MISSING src.affine_control.ddp.DDPSolver no such attribute
MISSING src.affine_control.residuals.compute_residual no such attribute
MISSING src.core.protocols.DynamicsProtocol no such attribute
MISSING src.golf_simulation.ball_flight.BallFlightModel no such attribute
MISSING src.tangent_models.examples.DoublePendulum no such attribute
```

| Page                                                  | Code                                                           |
| ----------------------------------------------------- | -------------------------------------------------------------- |
| `AD_DEFAULT_MAX_ITER`, `AD_DEFAULT_DT_INIT` (209–210) | `AD_MAX_ITERS`, `AD_DT_INIT` (`src/core/constants.py:85-88`)   |
| `AFFINE_DRIFT_MOCK_SOLVER` (161)                      | `AFFINEDRIFT_ENABLE_MOCK_DDP` (`src/affine_control/ddp.py:41`) |
| `GRAVITY_M_S2 = 9.80665` (185)                        | 9.81 (`src/core/constants.py:108`)                             |
| `EPSILON = 1e-12` (192)                               | 1e-6 (`src/core/constants.py:62`)                              |
| `result.n_iterations` (120)                           | `iterations` (`src/affine_control/swing_types.py:107`)         |

## Why It Is Wrong

The solvers integrate `x + dx·dt`, so `f` must return `dx/dt`; `src/core/optimizers/optimizer_factory.py:35` says "f(x, u) -> dx/dt". A user who follows the page and returns the next state gets a silently wrong trajectory.

## Impact

The printed ball-flight example fails on import. The documented environment variables have no effect and give no message. The dynamics error is the worst, because nothing fails.

## Fix Specification

1. Generate the page from the code. Write `scripts/generate_api_reference.py`, which imports a fixed list of modules and writes signatures, first docstring paragraphs and constant values.
2. Give it a `--check` mode that exits non-zero when the page is stale.
3. Until that lands, correct each row above, delete the missing names, and correct lines 83–84: the optimiser now refuses to run without a solver.
4. Do **not** add aliases to the code to make the page true.

## Tests to Add

In a new `tests/test_api_reference.py`:

- `test_every_documented_name_imports`: parse the module table → each name resolves with `getattr`.
- `test_documented_constants_match`: each constant row equals the value in `src.core.constants`.
- `test_documented_environment_variables_exist`: each `AD_` name on the page appears in `src/core/constants.py`.

## Acceptance Criteria

- [ ] The three tests fail on the current page and pass on the new one.
- [ ] Every code example on the page runs.

## Size and Dependencies

M. Follow AD-A-03, which changes this API.

## Reproduction Scripts

- [`api_ref_check.py.txt`](../evidence/AD-A/api_ref_check.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
