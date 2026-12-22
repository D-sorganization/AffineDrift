# AD-K-01: Drift-Control Sandbox "Club Length" and "Club Mass" Sliders Do Not Update the Club's Mass Properties

| Field                    | Value                                                                                                                            |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-K-01`                                                                                                                        |
| Severity                 | High                                                                                                                             |
| Category                 | scientific-accuracy                                                                                                              |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                             |
| Independent Verification | Confirmed by independent verifier                                                                                                |
| Domain                   | [AD-K](../domains/AD-K.md) — Website Implementation: Interactive Simulations, Build, Service Worker, Accessibility, CI and Gates |
| Suggested Issue Template | correction                                                                                                                       |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                                       |
| Size                     | M                                                                                                                                |
| Suggested Assignee       | Low-level agent                                                                                                                  |
| Wave                     | 1                                                                                                                                |
| Depends On               | None                                                                                                                             |
| Related                  | `AD-K-08`                                                                                                                        |
| Shares Files With        | `AD-K-03`, `AD-K-09`                                                                                                             |
| Owner Decision Needed    | No                                                                                                                               |
| Prior Coverage           | None. (F-AD-023 concerns a different pair of double-pendulum models.)                                                            |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                   |

## Verification Notes (Read First)

Written by the reviewer who tried to refute this finding. Where these notes disagree with the text below, the
notes govern.

I ran the shipped widget in Node and in headless Chromium. Moving club length from 1.1 m to 0.8 m or 1.3 m leaves the data table and the wrist chart range exactly the same (final row −1.751, 1.735 rad); only the drawing and the tip-acceleration readout change (17.08 to 55.65 or 9.554 m/s²). At 0.8 m the status still says valid, although the centre of mass is fixed at 0.84 m, beyond the club's end. A geometrically similar 0.8 m club would finish at (−1.20, −0.71) rad. Club mass does change the motion, but its inertia stays at 0.043 kg·m², so that part is narrower than the title suggests. One error in the fix: the mass slider has minimum 0.2, step 0.1 and value 0.32, and Chromium snaps it to 0.3. Scaling ratios would not be exactly 1 at the defaults unless the step is corrected too.

## Locations

- `articles/theory-part1.qmd` (lines 599-600)
- `js/drift-control-sandbox-ui.js` (lines 30-33)
- `js/drift-control-sandbox.js` (lines 116-133, 14-32, 28-32)
- `scripts/generate_widget_parity.py`
- `src/affine_control/double_pendulum_affine.py`
- `tests/e2e/drift-control-sandbox.spec.js`
- `tests/fixtures/widgets/drift-control-sandbox.parity.json`

## Problem

The sandbox reads four geometry/mass sliders and overrides only `l1`, `l2`, `m1`, `m2` on top of the default
parameter object. The club's centre-of-mass distance `l_c2 = 0.84 m` and central inertia
`I_c2 = 0.043 kg·m²` stay at their defaults. The mass matrix, potential and Coriolis terms use `l_c2` and
`I_c2` and never `l2`, so the "Club length (m)" slider changes only the drawn tip and the tip Jacobian — the
joint trajectory and the joint drift/input accelerations plotted in both charts are identical for every club
length. The slider minimum (0.8 m) is below the frozen `l_c2` (0.84 m), so the model then has its centre of
mass beyond the club tip. The "Club mass" slider scales the point mass from 0.2 to 1.5 kg while `I_c2` stays
fixed, so the implied radius of gyration about the centre of mass changes from 0.46 m to 0.17 m.

## Evidence

`js/drift-control-sandbox-ui.js:30-33`:

```js
  function compute() {
    const values = Object.fromEntries(SLIDERS.map(name => [name, readSlider(name)]));
    const params = DCS.makeParams({...DCS.DEFAULTS.params,
      l1: values.l1, l2: values.l2, m1: values.m1, m2: values.m2});
```

`js/drift-control-sandbox.js:28-32` (no `l2` anywhere in the inertia):

```js
function massMatrix(q, p) {
  const lc2 = p.l_c2;
  const off = p.m2 * p.l1 * lc2 * Math.cos(q[0] - q[1]);
  return [
    [(p.m1 / 4.0 + p.m2) * (p.l1 * p.l1), off],
    [off, p.m2 * lc2 * lc2 + p.I_c2],
  ];
}
```

`articles/theory-part1.qmd:599-600`:

```html
<label for="dcsb-l2"
  >Club length (m): <span id="dcsb-l2-value">1.1</span></label
>
<input id="dcsb-l2" type="range" min="0.8" max="1.3" step="0.05" value="1.1" />
```

Reproduction (`../evidence/AD-K/dcsb_club_length.js.txt`, which calls the repository module exactly as `compute()` does,
shoulder −20 N·m, wrist 0, `l1 = 0.75`, `m1 = 7`, `m2 = 0.32`):

```text
l2=0.8 l_c2=0.84 I_c2=0.043 COM beyond tip? true
   q(T)= -1.741817257442,1.680187881801  qd(T)= -14.4605298134,-10.4473193879
   M(q0)= [[1.164375,-0.0058866236959398245],[-0.0058866236959398245,0.268792]]
l2=1.1 l_c2=0.84 I_c2=0.043 COM beyond tip? false
   q(T)= -1.741817257442,1.680187881801  qd(T)= -14.4605298134,-10.4473193879
l2=1.3 l_c2=0.84 I_c2=0.043 COM beyond tip? false
   q(T)= -1.741817257442,1.680187881801  qd(T)= -14.4605298134,-10.4473193879
scaled club l2=0.8: q(T)=-1.201914,-0.714660 qd(T)=-4.8738,-33.1062
scaled club l2=1.1: q(T)=-1.741817,1.680188 qd(T)=-14.4605,-10.4473
scaled club l2=1.3: q(T)=-1.690354,2.675291 qd(T)=-13.4420,0.0803
m2=0.2: radius of gyration about COM = sqrt(I_c2/m2) = 0.4637 m
m2=1.5: radius of gyration about COM = sqrt(I_c2/m2) = 0.1693 m
```

The "scaled club" rows use `l_c2 = 0.84·l2/1.1` and `I_c2 = 0.043·(l2/1.1)²` and show how much a
geometrically consistent club changes the answer (club angular velocity at T from −10.4 to −33.1 rad/s at
0.8 m).

Refutation attempts: (a) checked whether `l2` enters the dynamics anywhere — it appears only in
`tipPosition` and `tipAccelerationSplit` (`js/drift-control-sandbox.js:116-133`); (b) checked for a test that
would have caught it — `js/drift-control-sandbox-ui.js` is one of three `js/*.js` files with no Jest test at
all, the parity fixture covers default parameters only, and `tests/e2e/drift-control-sandbox.spec.js` moves
only the torque sliders; (c) checked for a disclosure — the page prose says the club is "a point mass at its
center of mass plus a shaft-aligned rotary inertia" but nowhere says that club length is cosmetic.

## Why It Is Wrong

For a rigid club of length `l2`, the centre of mass lies on the club (`0 < l_c2 ≤ l2`) and both `l_c2` and
the central inertia scale with the club's size (for geometric similarity `l_c2 ∝ l2`, `I_c ∝ m·l2²`). A
slider labelled "Club length" whose only dynamical effect is nil, and which permits `l_c2 > l2`, reports the
response of a different (and for `l2 < 0.84` impossible) body than the one drawn. The widget is the
interactive illustration of the drift/input split on the first theory page.

## Impact

Any reader who moves "Club length" sees unchanged joint-acceleration charts and data-table values and may
conclude that club length does not affect the drift/control split; the true sensitivity is large (see the
scaled rows). "Club mass" responses are those of a club whose mass distribution changes shape as mass
changes. Only the default configuration (the one the parity fixture pins) is physically self-consistent.

## Fix Specification

1. In `src/affine_control/double_pendulum_affine.py` add a public helper
   `sandbox_params(l1: float, l2: float, m1: float, m2: float) -> DoublePendulumParams` that returns
   `DoublePendulumParams(m1, m2, l1, l2, gravity=GRAVITY_M_S2, l_c2=SANDBOX_CLUB_COM_M * (l2 / SANDBOX_DEFAULT_PARAMS.l2), I_c2=SANDBOX_CLUB_INERTIA_KG_M2 * (m2 / SANDBOX_CLUB_MASS_KG) * (l2 / SANDBOX_DEFAULT_PARAMS.l2) ** 2)`.
   Document the law in the docstring: fixed centre-of-mass fraction (0.84/1.1) and fixed
   radius-of-gyration fraction, i.e. a geometrically similar club. At the default slider values both ratios
   are exactly 1.0, so the defaults and every existing fixture value are bit-identical. Add the name to
   `__all__`.
2. In `DoublePendulumParams.__post_init__` add the precondition `l_c2 <= l2` (raise `ValueError` naming both
   values). First grep `tests/` and `src/` for `l_c2=` to confirm no existing caller violates it.
3. Mirror both in `js/drift-control-sandbox.js`: add `assert(lc2 <= l2, 'l_c2 must not exceed l2')` to
   `makeParams`, add `sandboxParams({l1, l2, m1, m2})` implementing the same two formulas from
   `DEFAULTS.params`, and export it on the `DriftControlSandbox` object.
4. In `js/drift-control-sandbox-ui.js::compute` replace the spread with
   `const params = DCS.sandboxParams(values);`.
5. In `articles/theory-part1.qmd` (sandbox block, lines 563–668): show the derived `l_c2` and `I_c2` next to
   the sliders (two read-only spans updated by `compute`), state the scaling law in one sentence, and correct
   "rotary inertia about the wrist" to "rotary inertia about the club's center of mass" (the code uses
   `m2·l_c2² + I_c2`). Update the module docstring lines 5–6 of `double_pendulum_affine.py`, which still say
   "a point mass `m2` at the middle of link 2".
6. Extend `scripts/generate_widget_parity.py::_sandbox_cases` with trajectory cases at the slider corners
   (`l2 ∈ {0.8, 1.3}`, `m2 ∈ {0.2, 1.5}`, built with `sandbox_params`) and regenerate
   `tests/fixtures/widgets/drift-control-sandbox.parity.json`.
7. Run `python3 -m scripts.regenerate_claim_audit_evidence` (the article is bound by trust ledgers) and add a
   change fragment.
8. Do not "fix" this by raising the slider minimum to 0.85, by removing the precondition, or by loosening
   the parity tolerances (1e-12 closed-form, 1e-9 integrated).

## Tests to Add

- `tests/test_drift_control_sandbox_widget.py::test_sandbox_params_scale_club_with_length_and_mass`:
  `sandbox_params(0.75, 1.1, 7.0, 0.32)` equals `SANDBOX_DEFAULT_PARAMS` exactly; for `l2 = 0.8`,
  `l_c2 == 0.84*0.8/1.1` and `I_c2 == 0.043*(0.8/1.1)**2` (rel 1e-15); for `m2 = 1.5`,
  `I_c2/m2 == 0.043/0.32` (rel 1e-15).
- `…::test_club_com_beyond_tip_is_rejected`: `DoublePendulumParams(m1=7, m2=0.32, l1=0.75, l2=0.8, l_c2=0.84)`
  raises `ValueError`.
- `tests/drift-control-sandbox.test.js`: parity over the new fixture cases; plus
  `club length changes the trajectory` — final `q` for `l2 = 0.8` and `l2 = 1.3` differ from the `l2 = 1.1`
  run by more than 0.1 rad. Sanity anchors from this audit (shoulder −20, wrist 0, T = 0.5 s, 500 steps):
  `l2 = 0.8 → q(T) ≈ (−1.201914, −0.714660)`, `l2 = 1.3 → q(T) ≈ (−1.690354, 2.675291)` (tolerance 1e-5;
  the authoritative values are those the Python generator writes).
- New `tests/drift-control-sandbox-ui.test.js` (jsdom): mount the widget markup, set `#dcsb-l2` to `0.8`,
  dispatch `input`, assert `#dcsb-now-drift-2` text changes and no element reports `data-valid="false"`.

## Acceptance Criteria

- [ ] `node ../evidence/AD-K/dcsb_club_length.js.txt`-style check: `q(T)` differs between `l2 = 0.8`, `1.1`, `1.3`.
- [ ] No slider combination yields `l_c2 > l2`; both languages reject it.
- [ ] Default-parameter parity cases are byte-identical to the current fixture.
- [ ] Parity fixture contains at least four non-default geometry cases and Jest/pytest parity passes at the
      existing tolerances.
- [ ] `js/drift-control-sandbox-ui.js` has a Jest test file.
- [ ] Page prose states the scaling law and the inertia reference point correctly.

## Size and Dependencies

M (≈200 lines including fixture regeneration). Independent of other findings; AD-K-08 (coverage floor) would
keep the new UI test from being deleted later.

## Reproduction Scripts

- [`dcsb_club_length.js.txt`](../evidence/AD-K/dcsb_club_length.js.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
