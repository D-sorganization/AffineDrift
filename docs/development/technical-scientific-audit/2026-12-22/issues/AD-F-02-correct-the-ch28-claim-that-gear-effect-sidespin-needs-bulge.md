# AD-F-02: Correct the Ch28 Claim That Gear-Effect Sidespin Needs Bulge, Roll, or a Tilted Normal

| Field                    | Value                                                                                                                                                                                           |
| ------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-F-02`                                                                                                                                                                                       |
| Severity                 | Medium                                                                                                                                                                                          |
| Category                 | scientific-accuracy                                                                                                                                                                             |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                                                                                            |
| Independent Verification | Not independently re-verified                                                                                                                                                                   |
| Domain                   | [AD-F](../domains/AD-F.md) — "The Physics of Golf" Chapters 19–End, Glossary, and the Impact/Ball-Flight Articles                                                                               |
| Suggested Issue Template | correction                                                                                                                                                                                      |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                                                                                                      |
| Size                     | S                                                                                                                                                                                               |
| Suggested Assignee       | Low-level agent                                                                                                                                                                                 |
| Wave                     | 2                                                                                                                                                                                               |
| Depends On               | `AD-M-11`                                                                                                                                                                                       |
| Related                  | None                                                                                                                                                                                            |
| Shares Files With        | `AD-F-03`, `AD-F-07`                                                                                                                                                                            |
| Owner Decision Needed    | No                                                                                                                                                                                              |
| Prior Coverage           | GP01 (Medium) and GP03 (Low), `golf-physics.md:20, 136`. Both are still present. New here: a numerical counterexample, the in-repo contradiction, and exact replacement text for both editions. |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                                                                                  |

## Locations

- `articles/The_Physics_of_Golf/chapters/ch28_impact_collision.tex` (lines 131, 157)
- `articles/The_Physics_of_Golf/quarto/ch28_impact_collision.qmd` (lines 148, 178)
- `articles/impact-mechanics-and-ball-flight.qmd`

## Problem

The worked example states that gear-effect sidespin requires face curvature or a tilted normal, and the qmd also equates the head centre-of-mass velocity change with the rotational contact-point term. Neither is correct. A flat face produces gear-effect spin whenever the head's centre of mass lies behind the face.

## Evidence

`ch28_impact_collision.qmd:148`:

```
For this planar strike, $\Delta\mathbf v_c=\Delta\boldsymbol\omega\times\mathbf r$ lies along $\hat n$ (the $M_{\rm eff}$ reduction above), not tangential to the face. **Gear-effect sidespin** (@sec-oblique_contact_spin) needs face bulge, roll, or friction coupled to a tilted normal—not this flat-face, centred-normal setup.
```

`ch28_impact_collision.qmd:178` and `ch28_impact_collision.tex:157`:

```
Face bulge, roll, or a tilted normal supply the geometric bias;
friction or tangential compliance supplies the spin impulse.
```

`ch28_impact_collision.tex:131`: "Here $\Delta\boldsymbol\omega\times\mathbf r$ is along $\hat n$ (the $M_{\rm eff}$ effect), not tangential; gear-effect sidespin needs bulge, …".

The same chapter contradicts this ten lines later (`qmd:167–169`, `tex:146`): "A realistic face also has a front-to-back offset $d$ from the centre of mass. … yaw contributes tangential velocity $\Delta v_{P,y}=d\Delta\omega_z$."

Reproduction, `../evidence/AD-F/gear_flat_face.py.txt` (planar, flat face, chapter values M = 0.200 kg, I_zz = 4.5×10⁻⁴ kg m², m = 0.04593 kg, R = 0.021335 m, e = 0.83, V = 50 m/s; Newton restitution on the normal, zero final tangential slip):

```
d=0.000 b=+0.020: Pn=3.3079 Pt=+0.00000 N s, head yaw=+147.02 rad/s, ball spin about vertical=   -0.00 rad/s =    -0.0 rpm, required mu=0.0000
d=0.040 b=+0.020: Pn=3.3124 Pt=+0.06948 N s, head yaw=+141.04 rad/s, ball spin about vertical= -177.25 rad/s = -1692.6 rpm, required mu=0.0210
d=0.040 b=-0.020: Pn=3.3124 Pt=-0.06948 N s, head yaw=-141.04 rad/s, ball spin about vertical= +177.25 rad/s = +1692.6 rpm, required mu=0.0210
d=0.020 b=+0.020: Pn=3.3090 Pt=+0.03583 N s, head yaw=+145.48 rad/s, ball spin about vertical=  -91.41 rad/s =  -872.9 rpm, required mu=0.0108
```

The site's own impact article reaches the same conclusion with a flat face: the listing in `articles/impact-mechanics-and-ball-flight.qmd` (head lever `(0.04, 0, 0.02)`, restitution `diag(0.8, 0, 0)`) returns ball spin 152.963 rad/s and the text at line 349 explains that "the off-centre normal impulse changes head rotation strongly enough to reverse the net tangential requirement".

## Why It Is Wrong

With a normal impulse $J\hat n$ at offset $\mathbf r=d\hat x+b\hat y$, the head yaws by $\Delta\omega_z=bJ/I_{zz}$ and the face point moves tangentially by $d\,\Delta\omega_z$. Friction opposes the resulting slip and spins the ball opposite to the head (the gear analogy). Only the special case $d=0$ gives no tangential motion. Bulge and roll are design compensations for the curvature this spin produces; they are not its cause. Separately, the head centre-of-mass change is $\Delta\mathbf v_c=-J\hat n/M$; $\Delta\boldsymbol\omega\times\mathbf r$ is the rotational part of the contact-point velocity change, so the two cannot be equated.

## Impact

A reader is taught that a flat-faced driver cannot produce gear effect, which inverts the standard account of why drivers have bulge. The stated required friction ratio in the counterexample (0.021) is an order of magnitude below the chapter's own illustrative μ = 0.2, so the effect is not marginal.

## Fix Specification

`ch28_impact_collision.qmd:148` — replace the two quoted sentences with:

```
For this purely heel–toe offset, the rotational part of the contact-point velocity change, $\Delta\boldsymbol\omega\times\mathbf r$, lies along $\hat n$ (the $M_{\rm eff}$ reduction above) and has no component tangential to the face; the head centre of mass separately changes by $\Delta\mathbf v_c=-J\hat n/M$. **Gear-effect sidespin** (@sec-gear_effect_spin_closure) requires a tangential contact-point velocity together with friction or tangential compliance. A flat face supplies that velocity as soon as the centre of mass sits a depth $d\ne0$ behind the face; this example sets $d=0$.
```

`ch28_impact_collision.tex:131` — replace "Here … gear-effect sidespin needs bulge, roll, or oblique contact" (through the end of that clause) with:

```
Here $\Delta\boldsymbol\omega\times\mathbf r$ is along $\hat n$ (the $M_{\rm eff}$ effect), not tangential, because this example sets the centre-of-mass depth $d=0$; gear-effect sidespin needs a tangential contact velocity---for a flat face, $d\ne0$---together with friction
```

`ch28_impact_collision.qmd:178` and `ch28_impact_collision.tex:157` — replace "Face bulge, roll, or a tilted normal supply the geometric bias;" with:

```
The centre-of-mass depth $d$ supplies the tangential contact velocity $d\,\Delta\omega_z$ even for a flat face; bulge, roll, or a tilted normal change the local normal and are used to compensate the resulting curvature;
```

Optionally add one sentence after `qmd:171` / `tex:150`: "With $d=0.04\,\mathrm m$, the no-slip closure for the example's head gives about $177\,\mathrm{rad/s}$ of ball spin about the vertical, opposite to the head yaw, for a tangential-to-normal impulse ratio near $0.021$."

## Tests to Add

- `tests/test_pog_ch28_gear_effect.py`: (a) solve the planar flat-face no-slip collision as in `../evidence/AD-F/gear_flat_face.py.txt`; assert spin = 0 at d = 0, |spin| = 177.25 ± 0.5 rad/s at d = 0.04, b = 0.02, with sign opposite to head yaw and antisymmetric in b; (b) text assertions on both editions that `needs face bulge`, `needs bulge` and `\Delta\mathbf v_c=\Delta\boldsymbol\omega\times\mathbf r` no longer occur.

## Acceptance Criteria

- [ ] Neither edition states that bulge, roll or a tilted normal is required for gear-effect sidespin.
- [ ] The qmd no longer equates $\Delta\mathbf v_c$ with $\Delta\boldsymbol\omega\times\mathbf r$.
- [ ] Both editions carry the same corrected statements (`mathdiff`-style equation parity still holds).
- [ ] The new test passes.

## Size and Dependencies

S. No dependencies. Closes prior GP01 and GP03.

---

## Merged Report AD-M-05: Withdraw the Claim That Gear-Effect Sidespin Needs Bulge, Roll or a Tilted Normal

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-05)

The chapter says gear-effect sidespin requires face bulge, roll, or a tilted normal. A flat face struck
square but off-centre produces sidespin through friction as soon as the contact point sits ahead of the head's
centre of mass, which every real clubhead has. The chapter's own next paragraph introduces that depth `d`,
then repeats the false prerequisite.

### Evidence (AD-M-05)

`ch28_impact_collision.qmd:148`: "**Gear-effect sidespin** (@sec-oblique_contact_spin) needs face bulge, roll, or
friction coupled to a tilted normal—not this flat-face, centred-normal setup."
`ch28_impact_collision.qmd:178`: "Face bulge, roll, or a tilted normal supply the geometric bias;".
`ch28_impact_collision.tex:131`: "gear-effect sidespin needs bulge, roll, or oblique contact (following section)."
`ch28_impact_collision.tex:157`: "Face bulge, roll, or a tilted normal supply the geometric bias;".
Independent 3-D impulse solve (`../evidence/AD-M/repro_gp01_gp03.py.txt`; m = 0.04593 kg, M = 0.2 kg, R = 0.021335 m,
κ = 0.4, I_zz = 4.5e-4 kg m², V = 50 m/s, e = 0.83, heel offset b = 0.02 m, flat face, normal parallel to the
head velocity, sticking tangential contact):

```text
d = 0.00 m: W = [[27.661151, 0], [0, 81.202917]]            J_t = 0          ball spin 0
d = 0.04 m: W = [[27.661151, -1.777778], [-1.777778, 84.758473]]
            J_n = 3.312354 N s, J_t = 0.069475 N s, J_t/J_n = 0.02097
            ball spin_z = -177.248 rad/s = -1692.6 rpm
```

### Fix Specification (AD-M-05)

1. `ch28_impact_collision.qmd:148`: replace the sentence beginning "**Gear-effect sidespin**" with: "**Gear-effect sidespin** (@sec-oblique_contact_spin) arises when head yaw from an off-centre normal impulse gives the contact point a tangential velocity, which needs a non-zero COM-to-face depth $d$; with $d=0$, as in this worked example, a flat face produces none. Bulge and roll are not required for the effect; they change the launch direction that offsets it."
2. `ch28_impact_collision.qmd:178`: replace "Face bulge, roll, or a tilted normal supply the geometric bias;" with "The depth $d$ together with the heel–toe offset supplies the normal–tangential coupling $W_{nt}=-d\,r_y/I_{zz}$; bulge, roll, or a tilted normal add further geometric bias;".
3. After line 171 add the 2×2 contact inverse-mass matrix with the three entries W_nn = 1/m + 1/M + r_y²/I_zz, W_tt = (1 + 1/κ)/m + 1/M + d²/I_zz, W_nt = −d·r_y/I_zz, and the sticking result J_t = −W_nt J_n / W_tt, with the numbers above as a worked example labelled illustrative.
4. Make the same three edits in `chapters/ch28_impact_collision.tex` (lines 131, 157 and after the paragraph that introduces `d`).
5. Put the numeric example in an importable function (`src/tools/flat_face_gear_effect.py::flat_face_gear_spin(d, b, ...)`) so the page number is bound to a test; do not inline a new calculation in the `.qmd`.

### Tests to Add (AD-M-05)

- `tests/test_flat_face_gear_effect.py::test_zero_depth_gives_zero_spin`: d = 0 → J_t == 0 exactly.
- `::test_reference_case`: inputs above → J_n = 3.312354 ± 1e-6 N s, J_t = 0.069475 ± 1e-6 N s, spin = −177.248 ± 1e-3 rad/s. Source: closed form in step 3.
- `::test_spin_sign_flips_with_offset_sign`: b → −b flips the sign.
- `tests/test_pog_ch28_gear_effect_contract.py` (marked `content_lint`): both twins must not contain "needs face bulge, roll" or "needs bulge, roll" and must contain `W_{nt}`.

### Acceptance Criteria (AD-M-05)

- [ ] Neither twin states that bulge, roll or a tilted normal is necessary for gear-effect spin.
- [ ] Both twins show the coupling term and the worked number, bound to the new test.
- [ ] `python3 scripts/check_title_case.py` and the Quarto render-coverage gate pass.

## Merged Report AD-M-38: Separate Centre-of-Mass and Rotational Velocity Changes in the Ch28 Impact Example

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-38)

The worked example writes the change of the head's centre-of-mass velocity as Δω × r. That expression is the
rotational part of the contact-point velocity change.

### Evidence (AD-M-38)

`ch28_impact_collision.qmd:148`: "For this planar strike, $\Delta\mathbf v_c=\Delta\boldsymbol\omega\times\mathbf r$
lies along $\hat n$ (the $M_{\rm eff}$ reduction above), not tangential to the face."
`../evidence/AD-M/repro_gp01_gp03.py.txt`, chapter inputs, V = 50 m/s, zero face depth:

```text
centre-of-mass change  -J/M n   = [-16.5394, 0, 0] m/s
rotational term        dw x r   = [ -2.9403, 0, 0] m/s
```

### Fix Specification (AD-M-38)

1. Replace the sentence with: "For this planar strike the centre of mass changes velocity by $\Delta\mathbf v_C=-(J/M)\hat n$ and the contact point by $\Delta\mathbf v_P=\Delta\mathbf v_C+\Delta\boldsymbol\omega\times\mathbf r$. The rotational term also lies along $\hat n$ here (it is the $r^2/I_{zz}$ part of $1/M_{\rm eff}$), so neither has a component tangential to the face."
2. Make this edit in the same PR as AD-M-05, which changes the next sentence.

### Tests to Add (AD-M-38)

- `tests/test_flat_face_gear_effect.py::test_com_and_contact_velocity_changes`: with J = 3.307875 N·s, Δv_C = −16.5394 m/s and Δω × r = −2.9403 m/s within 1e-3, and their sum equals −J/M_eff.

### Acceptance Criteria (AD-M-38)

- [ ] The two velocity changes have different symbols and the sum rule is stated.

## Reproduction Scripts

- [`gear_flat_face.py.txt`](../evidence/AD-F/gear_flat_face.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
