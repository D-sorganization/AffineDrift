# Counterfactual Bundle v2 Reference (#5911)

This page is the single reference for the `affinedrift.counterfactual-bundle/v2`
payload behind the #5911 Instantaneous Ledger and Matched Rollout views. It covers
every field of `data/ztcf/counterfactual_bundle_v2.schema.json` and every stage
that builds, gates or displays a bundle. `tests/test_counterfactual_bundle_v2_doc_5911.py`
fails if a field, an enum value, a stage, an entry point or a cited path drifts from
the code. Update this page in the same pull request as the schema or the module.

## What a Bundle Claims

A bundle is one **model-conditioned, matched-input** rollout. The reference and the
rollout share the same input `u(t)` and the same initial state. It carries the four
canonical operators (ADR-0062):

- `ztcf/1`: zero-torque drift, `a(q, v, 0)`.
- `zvcf/2`: control-only acceleration. It excludes gravity and the shaft's elastic
  preload. Gravity-only static acceleration is a separate quantity and is not ZVCF
  (WP-1, #5912).
- `zvbl/1`: zero-velocity baseline, which carries gravity, shaft stiffness and any
  held contact reaction.
- `zvcp/1`: zero-velocity composite, always `zvbl + zvcf`.

The instantaneous ledger closes as `a_total = ztcf + zvcf`. Rollout branches are
**not additive**: `additive_stacking_allowed` is always `false`, and the views
report each branch on its own, never as a sum of rollout deltas. A bundle never
claims muscle intent.

## Fields

<!-- cfb-v2-fields:begin -->
| Field | Type or value | Meaning |
| --- | --- | --- |
| `schema_version` | `affinedrift.counterfactual-bundle/v2` | Payload identity; any other value is refused. |
| `source_kind` | `teaching` or `upstreamdrift` | Teaching bundles come from `src/affine_control`; UpstreamDrift bundles must carry `upstreamdrift_revision` and `command` in `provenance`, and teaching bundles must not. |
| `contact_convention` | `frozen_reaction` or `resolved_contact` | How a wall or grip reaction is treated: held fixed and independent of control, or re-solved with the constraint at every sample. |
| `control_hold` | `zero_order` | Declared, never inferred: every input and held reaction keeps its sample value across the interval starting there, which is what makes the impulse recompute exact. |
| `operator_signatures` | object of `ztcf/1`, `zvcf/2`, `zvbl/1`, `zvcp/1` | The canonical operator versions the channels were computed with. |
| `additive_stacking_allowed` | `false` | Rollout deltas never stack; the verifier also refuses any derived stacked channel. |
| `switch_time_s` | number, at least 0 | Time from which the unilateral tip wall may act. The kernel fixes the wall at the tip's X position at the first sample at or after this time; before it the rollout is wall-free. `resolved_contact` then re-solves the wall reaction at every stage and restores the wall at each sample end; `frozen_reaction` holds the reaction solved at that sample, so the tip may drift through the wall. The input does not change here, and a switch at the last sample leaves the whole rollout wall-free. |
| `initial_preload_J` | number, at least 0 | Elastic energy `E` stored in the shaft at the first sample, in joules. The kernel also uses it to set the preload angle `theta_p = sqrt(2E/k)`, so the two agree only when the shaft starts at angle 0 or `2 theta_p`; the teaching builder refuses settings where they disagree. |
| `provenance` | object | `generator`, `generated_at` and `issue` (`#N`) always; `upstreamdrift_revision` (40-hex) and `command` only for UpstreamDrift bundles. |
| `t` | number array, at least 2 samples | Strictly increasing sample times in seconds. |
| `q` | number matrix | Generalised coordinates per sample. |
| `v` | number matrix | Generalised velocities per sample. |
| `a_total` | number matrix | Full acceleration per sample; closes against `ztcf + zvcf`. |
| `a_zv_full` | number matrix | Zero-velocity acceleration with control; `zvcf` must equal `a_zv_full - zvbl` (single gravity count). |
| `ledger_components` | object of `ztcf`, `zvcf`, `zvbl`, `zvcp` matrices | The four operator channels per sample. |
| `E_mech` | number array | Mechanical energy per sample: kinetic plus gravitational plus shaft elastic energy. |
| `E_dot` | number array | Rate of change of `E_mech`; must equal `P_joint - P_diss + P_ext`. |
| `P_joint` | number array | Power delivered by the joint inputs. |
| `P_diss` | number array | Dissipated power; never negative (passivity). |
| `P_ext` | number array | Power from external loads. Under `frozen_reaction` it is the power of the held wall reaction, and zero before the switch. Verified with a `plant`, it must equal that power at every sample; without a `plant`, any nonzero value is refused. |
| `u_ref` | number matrix | Reference input history. |
| `u_rollout` | number matrix | Rollout input history; must equal `u_ref` exactly (matched input). |
| `x_ref_0` | number array | Reference initial state. |
| `x_rollout_0` | number array | Rollout initial state; must equal `x_ref_0` exactly. |
| `contact_force_N` | number array, never negative | Recorded wall reaction history: for `resolved_contact` the energy-equivalent mean force of each discrete contact event over the interval ending at that sample; identically zero for `frozen_reaction`, whose held reaction stays in `P_ext`. |
| `W_impulse_J` | number array, never negative | Cumulative impulse work per contact episode (joules); the verifier rebuilds it from `contact_force_N` and rejects a forged record, and the work-energy balance charges it to the constraint. |
| `lossless` | boolean | When `true`, `u_ref`, `P_diss`, `P_ext`, `contact_force_N` and `W_impulse_J` must be zero and `E_mech` must not drift. |
<!-- cfb-v2-fields:end -->

## Pipeline Stages

<!-- cfb-v2-stages:begin -->
| Stage | File | Entry point | Fails closed with |
| --- | --- | --- | --- |
| Shaft-flex kernel | `src/affine_control/shaft_flex_counterfactuals.py` | `integrate_counterfactual_rollout` | — |
| Contact-branch operator recompute | `src/affine_control/contact_branch_operators.py` | `recompute_rollout_operators` | — |
| Plant and rigid-body terms | `src/affine_control/shaft_flex_plant.py` | `PlanarShaftFlexPlant` | — |
| Teaching bundle builder | `src/affine_control/counterfactual_teaching_bundle.py` | `build_teaching_bundle` | `TeachingBundleSettingsError` |
| Teaching bundle CLI | `scripts/generate_counterfactual_teaching_bundle.py` | `main` | — |
| Schema gate | `src/affine_control/counterfactual_bundle_v2.py` | `validate_counterfactual_bundle` | `CounterfactualBundleSchemaError` |
| Ledger conservation | `src/affine_control/rollout_ledger_conservation.py` | `verify_rollout_ledger_conservation` | `RolloutLedgerError` |
| Ledger row parity | `src/affine_control/shaft_flex_ledger_parity.py` | `verify_ledger_rollout_parity` | `LedgerParityContractError` |
| Ledger view projection | `src/affine_control/counterfactual_ledger_view.py` | `project_ledger_view` | `LedgerViewProjectionError` |
| Ledger view CLI | `scripts/generate_counterfactual_ledger_view.py` | `main` | — |
| Ledger and rollout view-model | `js/counterfactual-ledger-rollout.js` | `createLedgerRolloutController` | — |
| Instantaneous Ledger presenter | `js/counterfactual-ledger-ui.js` | `mountInstantaneousLedger` | — |
| Gravity notation audit | `src/affine_control/gravity_counterfactual_notation_audit.py` | `audit_gravity_sign_and_units` | `GravityNotationAuditError` |
| Private teaching draft | `scripts/render_counterfactual_views.py` | `main` | — |
<!-- cfb-v2-stages:end -->

The stages work as follows:

- **Kernel:** the kernel raises a plain `ValueError` on bad plant or input data.
- **Teaching bundle:** the builder reads its numbers from
  `config/counterfactual_teaching_bundle_5911.json`, never from code.
- **CLI:** `python -m scripts.generate_counterfactual_teaching_bundle --out bundle.json`
  writes a bundle only after both gates pass. It exits 1 on any contract failure.
- **Ledger rows:** these follow `schemas/shaft_flex_ledger_row_v1.schema.json`.
- **Ledger view projection:** `project_ledger_view` turns a teaching bundle that passed both
  gates into the ledger-only input of `validateLedgerViewV2`. The multi-branch Matched Rollout projection is
  deliberately absent: a bundle carries no branch rollouts, and the plotted quantity, its unit
  and the branch dynamics await an owner decision. `computeRolloutCursor` throws on this view.
  The view also declares `acceleration_unit`, which is `rad/s^2` for the teaching plant because
  both its coordinates are angles in radians. The browser refuses a view with a missing or
  unknown unit, and the presenter shows the declared one. The full v2 bundle schema is
  unchanged and has no such field.
- **Ledger view CLI:** `python -m scripts.generate_counterfactual_ledger_view --out view.json`
  atomically writes that view; it exits 1 and writes nothing on any contract failure.
- **View-model:** the view-model in `js/counterfactual-ledger-rollout.js` is DOM-free.
  It throws on any contract deviation and labels every view
  "Model-conditioned · Matched-input u(t)".
- **Gravity notation audit:** `audit_gravity_sign_and_units` is the physics gate.
  `audit_notation_markdown_gravity` is a future gate on notation prose: it requires
  `z_up_rh`, `g_0 = 9.80665` and `zvcf/2`, and rejects any negative `g_0` and any `zvcf/1`
  not worded as the legacy alias. `NOTATION.md` does not yet conform (it has no `z_up_rh`
  token and gives `g_0` as 9.81); a test pins that, and conforming it is a scoped follow-up.

## Ledger Conservation Checks

`verify_rollout_ledger_conservation` raises a `RolloutLedgerError` subclass for each
of the following:

| Contract | Check | Raised on failure |
| --- | --- | --- |
| REQ-5911-E1/E2 | Required fields present, shapes consistent, values finite and real | `RolloutContractError` |
| INV-5911-E1 | Instantaneous closure `a_total = ztcf + zvcf`, single gravity count, power-rate closure, passivity; with a `plant`, all wall-free and contact-branch operator channels are recomputed against `recompute_rollout_operators` (#5911, #6362) | `EnergyConservationError` |
| INV-5911-E2 | Cumulative work-energy balance under the declared `zero_order` hold, including `W_impulse_J`; with a `plant`, a `frozen_reaction` multiplier is rebuilt from the recorded switch state, charged as exact work, and must reproduce `P_ext` within 1e-11 W; without a `plant`, a `frozen_reaction` bundle with nonzero `P_ext` is refused as unverifiable; zero drift when `lossless` | `EnergyConservationError`; `RolloutContractError` for the missing `plant` |
| INV-5911-E4 | `W_impulse_J` rebuilt within 1e-9 J from the recorded `contact_force_N` history, and each event step replayed with the kernel integrator from its recorded start state so state, `E_mech` and removed work must match; the replayed interval is excluded from the quadrature balance (needs the `plant` argument; a recorded force without one is refused) | `EnergyConservationError` |
| INV-5911-E3 | No stacking, identical `u`, identical initial state | `RolloutStackingError` |

### Acceleration Closure Bound

The acceleration checks compare each row (sample) with its own bound (#6361):
`residual <= tol * max(1, s)`. Here `s` is the largest absolute entry of the row's three
operands, and the floor of 1 is 1 rad/s². Round-off grows with the accelerations, so a fixed
limit refused correct bundles at high load. Reported residuals stay in raw rad/s².

| Check | `tol` | Where |
| --- | --- | --- |
| `a_total = ztcf + zvcf` | 1e-11 | Ledger conservation |
| `a_zv_full = zvbl + zvcf` (single gravity count) | 1e-12 | Ledger conservation |
| `a_total = ztcf + zvcf` and `zvcp = zvbl + zvcf` | 1e-12 | Ledger row parity, view projection and view-model |
| Plant operator recomputation (`ztcf`, `zvcf`, `zvbl`, `zvcp`, `a_total`, `a_zv_full`) | 1e-11 | Ledger conservation (with `plant`, all rollout samples) |

### Plant Operator Recomputation Coverage

Internal acceleration identities alone cannot catch a bundle that moves gravity
consistently from `ztcf` into `zvcf`, `zvcp` and `a_zv_full` (#6362) or drops a
contact-branch reaction or projection after `switch_time_s` (#5911). When
`verify_rollout_ledger_conservation` is given a `plant`, it recomputes all six
acceleration channels across every sample with `recompute_rollout_operators`
(which shares the single `evaluate_sample_operators` evaluator with
`compute_instantaneous_operators`) within the row-scaled `1e-11 * max(1, s)` bound:

- **Wall-free samples:** every sample strictly before the wall can act
  (`t < switch_time_s`), and every sample of the rollout when `switch_time_s` lies
  at the last sample.
- **Contact-branch samples (`t >= switch_time_s` when switching before the end):**
  rebuilt deterministically from the recorded trajectory and switch state — the
  held wall multiplier for `frozen_reaction`, and the per-sample unilateral
  multiplier and active mask for `resolved_contact` (carrying the final step's
  contact state to the terminal sample, matching the kernel).
- **Without a `plant`:** operator channels are not recomputed.
  `RolloutEnergyReport.operators_recomputed` is `False`,
  `operator_samples_recomputed` is `0`, `plant_operator_recompute` is absent from
  `checks_run`, and `verification_status` is `IDENTITIES_ONLY` rather than `VERIFIED`.

Power, energy, preload, replay and time tolerances are absolute and do not scale.

This bound has a known limit. When `ztcf` and `zvcf` nearly cancel in one coordinate, a small
relative error in that small `a_total` entry can pass. At 200 N·m, one row has
1070.0 − 1070.7 = −0.69 rad/s²; a relative change of 1e-9 there is 7e-10 rad/s², below the
1.07e-9 bound. The same relative change to a row's largest `a_total` entry is refused unless
the whole `a_total` cancels to under a thousandth of `s` (a hundredth for the 1e-11 check). One
extra gravity count, tens of rad/s², is refused. The largest clean round-off in the random
states sampled for #6361 was 2.4e-14 of `s`, 41 times below the 1e-12 bound. Tests pin both
the bound and this limit.

## Private Teaching Draft

Run `python -m scripts.render_counterfactual_views --out /path/to/draft.html` with Quarto
on PATH. The renderer builds one checked teaching bundle and embeds its ledger and original
state and input samples in `docs/development/counterfactual-views.qmd`. The standalone HTML
uses local assets and `docs/development/counterfactual-views.js`. It stays outside site
navigation and the site build. Test with `node --test tests/counterfactual-views.browser.js`
using Playwright Chromium or set `CHROMIUM_PATH` to the local browser executable.

The two sliders select the same frame. The Matched Rollout table shows the single run’s
angles, rates and reference and rollout torques in the teaching plant’s units. It supplies no
branch comparison. Branch dynamics, quantity and unit still need an owner decision and a
corresponding schema. UpstreamDrift flexible-shaft traces remain unavailable pending a
verified export with revision and command. No published article consumes this draft.
