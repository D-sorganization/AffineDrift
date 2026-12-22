# AD-I-03: Print the Club-Side Moment Work and Stop Comparing Joint-Force Work With Relative Wrist-Actuator Work

| Field                    | Value                                                                                                                                                                  |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-I-03`                                                                                                                                                              |
| Severity                 | Medium                                                                                                                                                                 |
| Category                 | scientific-accuracy                                                                                                                                                    |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                                                                   |
| Independent Verification | Not independently re-verified                                                                                                                                          |
| Domain                   | [AD-I](../domains/AD-I.md) — Biomechanics Monographs: Proximal-to-Distal Energy Transfer, Wrist, Muscles, Motor Learning                                               |
| Suggested Issue Template | correction                                                                                                                                                             |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                                                                             |
| Size                     | M                                                                                                                                                                      |
| Suggested Assignee       | Low-level agent                                                                                                                                                        |
| Wave                     | 2                                                                                                                                                                      |
| Depends On               | None                                                                                                                                                                   |
| Related                  | `AD-I-02`                                                                                                                                                              |
| Shares Files With        | `AD-I-02`, `AD-I-05`, `AD-I-08`, `AD-M-06`                                                                                                                             |
| Owner Decision Needed    | No                                                                                                                                                                     |
| Prior Coverage           | Related to the upstream adjudication's ledger items; the main article was corrected (`:1170`), the monograph chapters were not. Not reported in the 2026-12-02 review. |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                                                         |

## Locations

- `articles/proximal-distal-energy-transfer.qmd` (lines 1166)
- `articles/proximal_distal_energy_transfer/chapters/_ch07_results.qmd` (lines 144-157, 145-147, 153-157, 243-244)
- `articles/proximal_distal_energy_transfer/chapters/_ch08_discussion.qmd` (lines 16-19)

## Problem

The monograph says joint-force power dominates "the two reported interface channels supplying the club" and supports it with 131.7 J against "25.7 J of late wrist actuator work". The 25.7 J figure is relative wrist-actuator work, `∫τ_w θ̇₂ dt`, which is the actuator's work on the arm-plus-club system. The work the wrist moment does on the club is `∫(τ_w − b_w θ̇₂)(θ̇₁ + θ̇₂) dt`. That number is never printed anywhere in the article family.

## Evidence

`_ch07_results.qmd:153-157`:

> `then surges in the final ~0.1 s to dominate the two reported interface` > `channels supplying the club` > `(late-half integral 131.7 J versus 25.7 J of late wrist actuator work).`

`_ch08_discussion.qmd:16-19`:

> `passive late energy pathway (joint-force transfer of 131.7 J versus` > `25.7 J of late wrist work in the grid-selected swing) is White's parametric` > `transfer made explicit in Robertson-Winter accounting`

The main article states the rule these sentences break, `proximal-distal-energy-transfer.qmd:298`:

> `A club-energy ledger must use club-side moment power; substituting relative joint-actuator power leaves out exchange with the arm.`

Upstream source of the 25.7 J, `run_experiments.py:201-202`: `wrist_power = powers["muscle_moment_power"]` followed by `wrist_early, wrist_late = _split_integrals(wrist_power, t_c, split=half)`. The club-side quantity exists (`swing_model.py:224`, `moment_power_on_club = net_wrist_moment * omega_club`) but is not integrated into the budget.

Reproduction: `../../../../venv/bin/python dp_ledger2.py` in the work directory (restrain 10 N·m then drive 15 N·m at 0.100 s, shoulder 60 N·m):

```
late : Wforce=131.983  club-side moment work=44.075 (actuator 56.527, damper -12.452)
       rel wrist-actuator work=25.807  actuator-on-arm work=-30.720  shoulder work=122.879
       dK2=180.824 dU2=-4.765 dE2=176.058 force+clubmoment=176.058 dK1=-36.120
whole: Wforce=130.977 clubmoment=48.291 (act 60.832, damp -12.541) rel act=24.040
       moment share of club energy supply = 26.9%   'relative actuator' share if misused = 15.5%
```

`grep -rn "44\.[01] J\|56\.5 J\|club-side moment work"` over the main article, monograph and companion returns nothing.

## Why It Is Wrong

Robertson and Winter's segment accounting assigns to a segment the joint-force power `F·v_joint` plus the moment power `M·ω_segment` with the segment's absolute angular velocity. The late club kinetic-energy gain of 180.8 J is supplied by 132.0 J of joint-force work, 44.1 J of net wrist-moment work on the club (56.5 J from the actuator torque, −12.5 J from the wrist damper) and 4.8 J from gravity. The printed pair 131.7 + 25.7 = 157.4 J cannot close a gain of about 181 J. The difference between 56.5 J and 25.8 J is 30.7 J that the wrist torque removes from the arm and delivers to the club; reporting 25.7 J hides that transfer, which is itself a proximal-to-distal pathway and central to the article's subject.

The qualitative claim holds with the right numbers: joint-force work is 3.0 times the net club-side moment work (2.3 times the actuator part), not 5.1 times.

## Impact

The monograph overstates the dominance ratio by about 70 %, labels a system-level quantity as a club-supply channel, and contradicts its own methods chapter (`_ch06_methods.qmd:125-138`) and the main article. The early-drive program shows why this matters: there the club-side moment supplies 48.1 % of club energy over the whole swing.

## Fix Specification

1. In UpstreamDrift `scripts/research/proximal_distal_energy/run_experiments.py:200-216`, add to the returned budget: `club_moment_work_early_j`, `club_moment_work_late_j` (integrating `powers["moment_power_on_club"]`), the actuator-only part `∫τ_w(θ̇₁+θ̇₂)dt`, the damper part, `club_gravity_work_{early,late}_j`, and a closure residual `club_ke_gain − (force + club_moment + gravity)`. Keep the existing `wrist_actuator_work_*` keys, renamed in prose to "relative wrist-actuator work (system ledger)".
2. Regenerate `fig_energy_budget` and the results snapshot; add the club-side moment bar to the figure.
3. Replace `_ch07_results.qmd:153-157` with: "then surges in the final ~0.1 s. Over the late half the club's 180.8 J kinetic-energy gain is supplied by 132.0 J of joint-force work, 44.1 J of net wrist-moment work on the club (56.5 J from the actuator torque acting through the club's absolute rate, −12.5 J from wrist damping) and 4.8 J of gravity work. The relative wrist-actuator work, 25.8 J, is the actuator's contribution to the arm-plus-club system; the remaining 30.7 J of the actuator's club-side work is drawn from the arm." Use the regenerated values from step 1 if they differ in the last digit.
4. Replace `_ch08_discussion.qmd:16-19` with "(joint-force work of 132.0 J versus 44.1 J of net club-side wrist-moment work in the grid-selected swing)".
5. Revise summary item (iv) at `_ch07_results.qmd:243-244` to "joint-force work is about three times the net club-side moment work in the late half".
6. In `proximal-distal-energy-transfer.qmd:1170`, add the club-side numbers after "plus gravitational work if only kinetic energy is counted", and add a four-row table (programs × early/late: joint-force, club-side moment, gravity, ΔK_club). Update finding 4 at `:1366` to cite the table.
7. Update the caption at `_ch07_results.qmd:145-147` to name the added channel.
8. Do **not** delete the relative-actuator figure; it is the correct term in the whole-system ledger. Do not round the closure residual away.

## Tests to Add

- UpstreamDrift: a test that `club_ke_gain_late_j` equals `joint_force_transfer_late_j + club_moment_work_late_j + club_gravity_work_late_j` within `1e-3 J` for the four representative programs.
- AffineDrift: add `club_moment_work_late_j` to the numeric-claims check so the prose value is bound to the snapshot.

## Acceptance Criteria

- [ ] A table with joint-force, club-side moment (actuator and damper), gravity and ΔK_club for early and late halves is printed and closes.
- [ ] No sentence presents 25.7 J as a channel "supplying the club".
- [ ] The 30.7 J arm-to-club moment transfer is stated.
- [ ] The closure test passes upstream.

## Size and Dependencies

M. Upstream change first, then re-pin and re-project. Shares the upstream re-pin with AD-I-02.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
