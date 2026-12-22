# AD-A-07: Account for Impact Energy in the Resolved-Contact Shaft Rollout

| Field                    | Value                                                 |
| ------------------------ | ----------------------------------------------------- |
| Audit ID                 | `AD-A-07`                                             |
| Severity                 | Medium                                                |
| Category                 | numerical-method                                      |
| Auditor Confidence       | Confirmed-Reproduced                                  |
| Independent Verification | Not independently re-verified                         |
| Domain                   | [AD-A](../domains/AD-A.md) — Python Scientific Kernel |
| Suggested Issue Template | Bug report                                            |
| Suggested Labels         | `bug`                                                 |
| Size                     | M                                                     |
| Suggested Assignee       | Low-level agent                                       |
| Wave                     | 2                                                     |
| Depends On               | None                                                  |
| Related                  | None                                                  |
| Shares Files With        | None                                                  |
| Owner Decision Needed    | No                                                    |
| Prior Coverage           | none; referenced in code as issue #5911               |
| Baseline Commit          | `d3e1c0dd8822`                                        |

## Locations

- `config/counterfactual_teaching_bundle_5911.json` (lines 19-23)
- `src/affine_control/rollout_ledger_conservation.py` (lines 208-217)
- `src/affine_control/shaft_flex_counterfactuals.py` (lines 188-193, 206-228, 343-344, 496-515)
- `tests/test_affine_control/test_shaft_flex_counterfactuals_5911.py` (lines 94-109)

## Problem

In `resolved_contact` mode the kernel removes incoming normal velocity by projection after each step. The kinetic energy removed is not recorded in any ledger channel. The repository's own verifier therefore rejects every contact rollout I tried. The shipped teaching bundle and the verifier test never meet the problem, because both switch contact on at the last instant, so no contact step is integrated.

## Evidence

`src/affine_control/shaft_flex_counterfactuals.py:343-344`:

```python
        if wall_x is not None and contact_convention == "resolved_contact":
            advanced = _project_contact(plant, advanced, wall_x)
```

`../evidence/AD-A/shaft_contact_ledger.py.txt`:

```text
shipped settings: switch_time_s=0.025 == t_end_s=0.025 ; last integration step starts at t=0.024875
 shipped-settings bundle: max|P_ext| = 0.000e+00 W ; samples with a wall reaction = 0 of 201 ; verifier ok=True
 [tip swings into the wall] E_mech jump over the switch step = -1.4594e+00 J ; max|closure residual| = 1.454e+00 J ; EnergyConservationError: cumulative work-energy balance failed: 1.4539166318777395 J
 [tip at rest on wall, torque pushes (no impact)] E_mech jump over the switch step = +1.5120e-05 J ; max|closure residual| = 3.112e-06 J ; EnergyConservationError: cumulative work-energy balance failed: 3.1124798180459656e-06 J
```

In a second case (`../evidence/AD-A/shaft_flex_check.py.txt`) the tip meets the wall at 4.705 m/s and mechanical energy falls from 21.714 J to 16.434 J in one step.

## Why It Is Wrong

A perfectly plastic normal impact loses `½ (J v)² / (J M⁻¹ Jᵀ)`. That loss is physical and should be a ledger term. The test author knew of it: the docstring at `tests/test_affine_control/test_shaft_flex_counterfactuals_5911.py:97-98` says "a resolved impact removes normal kinetic energy". The kernel instead leaves the loss inside `energy_closure_residual_J`, where it looks like integration error. The third case shows a separate 3e-6 J error without any impact, from the first-order position projection.

## Impact

The published bundle declares `resolved_contact` and passes verification without exercising it. Anyone who supplies real contact data gets a conservation error for a correct physical event.

## Fix Specification

1. Make `_project_contact` return the state and the energy change it causes. Compute the total mechanical energy before and after the projection with the kernel's own energy functions.
2. Split it into `impact_loss_J`, from the closed form above, and `projection_correction_J`, the remainder.
3. Accumulate both in `_integrate_states` and emit them in `rollout_ledger`.
4. In `rollout_ledger_conservation.py`, include `impact_loss_J` in the balance and require it to be non-negative and non-decreasing. Bound `projection_correction_J` by its own documented tolerance.
5. Extend the v2 bundle schema with these as optional fields, treated as zero when absent, so existing bundles stay valid.
6. Until then, mark the shipped bundle as contact-free, or set `switch_time_s` inside the span with a real contact.
7. Do **not** raise the 1e-9 J tolerance. Do not set `P_ext` to a one-sample spike to absorb the impulse.

## Tests to Add

In `tests/test_affine_control/test_shaft_flex_counterfactuals_5911.py`, using the shipped plant:

- `test_impact_loss_closes_the_ledger`: `q0 = (2.0, 0.2)`, `v0 = (−3.0, −1.0)`, zero torque, switch at 0.0125 s, end 0.025 s, `dt = 1.25e-4` → the verifier passes and `impact_loss_J[-1] > 1 J`.
- `test_impact_loss_matches_closed_form`: the loss at the switch step equals `½ (J v)²/(J M⁻¹ Jᵀ)` (rel 1e-3).
- `test_teaching_bundle_exercises_contact`: the bundle has at least one sample with a wall reaction, or declares itself contact-free.

## Acceptance Criteria

- [ ] Contact rollouts pass the verifier with its tolerance unchanged.
- [ ] Impact loss is visible as its own channel.

## Size and Dependencies

M. Schema change; the schema exists in two places (`schemas/` and `data/ztcf/`).

## Reproduction Scripts

- [`shaft_contact_ledger.py.txt`](../evidence/AD-A/shaft_contact_ledger.py.txt)
- [`shaft_flex_check.py.txt`](../evidence/AD-A/shaft_flex_check.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
