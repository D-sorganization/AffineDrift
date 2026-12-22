# AD-C-01: ABA Physical-Acceleration Recovery Adds Base-Frame Gravity to Body-Frame Accelerations

| Field                    | Value                                                                                                  |
| ------------------------ | ------------------------------------------------------------------------------------------------------ |
| Audit ID                 | `AD-C-01`                                                                                              |
| Severity                 | Medium                                                                                                 |
| Category                 | scientific-accuracy                                                                                    |
| Auditor Confidence       | Confirmed-Reproduced                                                                                   |
| Independent Verification | Not independently re-verified                                                                          |
| Domain                   | [AD-C](../domains/AD-C.md) — The Geometry of Motion, Volume 0: Mathematical and Mechanical Foundations |
| Suggested Issue Template | correction                                                                                             |
| Suggested Labels         | `content-correction`, `needs-verification`                                                             |
| Size                     | S                                                                                                      |
| Suggested Assignee       | Low-level agent                                                                                        |
| Wave                     | 2                                                                                                      |
| Depends On               | None                                                                                                   |
| Related                  | `AD-C-05`                                                                                              |
| Shares Files With        | `AD-C-06`                                                                                              |
| Owner Decision Needed    | No                                                                                                     |
| Prior Coverage           | Related to GMB01 (extends: the defect is in the remediation text GMB01 introduced)                     |
| Baseline Commit          | `d3e1c0dd8822`                                                                                         |

## Locations

- `AGENTS.md`
- `articles/The_Geometry_of_Motion/Volume_0/chapters/ch10_articulated_body_algorithm.tex` (lines 183)
- `articles/The_Geometry_of_Motion/quarto/vol0_ch10_articulated_body_algorithm.qmd` (lines 285, 80)
- `src/tools/articulated_body_examples.py`
- `tests/test_aba_fixed_base_gravity_contract.py` (lines 15-18)

## Problem

The GMB01 fix corrected the sign of the fixed-base initialisation and added a rule for recovering physical
acceleration: `a^phys = a + g_phys`. The chapter expresses every spatial acceleration in its own body frame, but
defines `g_phys` by its base-frame components. The printed rule therefore adds vectors in different frames. It
is right only for a body whose frame is aligned with the base. The chapter applies it explicitly to a floating
pelvis and to accelerometer comparison, where the frame is rotated.

The print twin has a second problem: it never received the GMB01 wording at all, and the contract test reads
only the web file.

## Evidence

Chapter convention, `vol0_ch10_articulated_body_algorithm.qmd:80`:

> Use angular-first spatial motion $\mathcal V_i=(\omega_i,v_{O_i})$ and moment-first spatial force
> $\mathcal F_i=(n_{O_i},F_i)$, expressed in body frame $i$.

Recovery rule, `:285`:

> let $\mathbf{g}_{\mathrm{phys}}$ be spatial physical gravity: zero angular part, then the linear part stored on
> `DynamicsLoads.gravity` (default $(0,-9.81,0)\,\mathrm{m\,s^{-2}}$ with $+y$ upward). Set the algorithmic root
> acceleration to $a_0=-\mathbf{g}_{\mathrm{phys}}$. Physical spatial acceleration is
> $a^{\mathrm{phys}}=a+\mathbf{g}_{\mathrm{phys}}$ for a fixed root and a floating root

Floating-root use, `:363`:

> Recover $a_0^{\mathrm{phys}}=a_0+\mathbf{g}_{\mathrm{phys}}$ before interpreting pelvis acceleration or comparing
> with accelerometers.

Print twin, `ch10_articulated_body_algorithm.tex:183`, still the pre-fix wording with no recovery relation:

> For a stationary base in a uniform gravitational field $g$, set the algorithmic base acceleration to
> $a_0=(0,-g)$.

Contract test, `tests/test_aba_fixed_base_gravity_contract.py:15-18`, pins the frame-inconsistent strings and
loads only the `.qmd`:

```python
_REQUIRED = (
    r"a_0=-\mathbf{g}_{\mathrm{phys}}",
    r"a^{\mathrm{phys}}=a+\mathbf{g}_{\mathrm{phys}}",
    r"a_0^{\mathrm{phys}}=a_0+\mathbf{g}_{\mathrm{phys}}",
```

Reproduction: `timeout 120 <venv>/python ch10_recovery_check.py` in the work directory. Part (a) uses the
repository's own `forward_dynamics` on one link hanging straight down at rest. Part (b) uses Pinocchio with a
free body whose frame is rotated 90° about z.

```
(a) qdd = [-0.]  (equilibrium: body is physically at rest)
    algorithmic a_1 (body frame)          = [ 0.    0.   -0.   -9.81  0.    0.  ]
    printed recovery  a_1 + g_phys         = [ 0.    0.   -0.   -9.81 -9.81  0.  ]  |.| = 13.873435046880063
    frame-consistent  a_1 + X_1 g_phys     = [ 0.  0. -0.  0.  0.  0.]
(b) free body at rest, root frame rotated 90 deg about z
    physical root acceleration, root-frame components (lin, ang) = [-9.81 -0.    0.    0.    0.    0.  ]
    algorithmic a_0 = [0. 0. 0. 0. 0. 0.]  printed recovery gives linear [ 0.   -9.81  0.  ]  correct is [-9.81 -0.    0.  ]
```

## Why It Is Wrong

The algorithmic and physical accelerations obey the same outward recursion
`a_i = X_i a_{λ(i)} + c_i + S_i q̈_i`. Their difference `d_i = a_i^phys − a_i` therefore obeys
`d_i = X_i d_{λ(i)}` with `d_0 = g_phys`. `X_i` is not the identity when the body frame is rotated, so
`d_i ≠ g_phys` in components. Because `g_phys` has zero angular part, `X_i` acts on it as a pure rotation:
`d_i = (0, E_i g)`, where `E_i` takes base-frame components to body-`i` components.

The repository's solver does this correctly for the initialisation
(`src/tools/articulated_body_examples.py:189-190` applies `tree.transform[body] @` to the base acceleration).
Only the printed recovery omits the transform. Featherstone's fictitious-acceleration device (_Rigid Body
Dynamics Algorithms_, 2008, §5.3) sets `a_0 = −a_g` in base coordinates and propagates it through the same
transforms.

## Impact

A reader who follows the printed rule for a hanging link at rest obtains a physical acceleration of 13.87 m/s²
for a body that is not moving. For a tilted pelvis the error is 2g·sin(θ/2) in the linear part, about 5.1 m/s²
at 30°. The chapter directs readers to use exactly this rule before comparing with accelerometers. Readers of
the PDF see neither the sign clarification nor any recovery rule.

## Fix Specification

1. In `vol0_ch10_articulated_body_algorithm.qmd:285`, replace the two sentences from "let
   $\mathbf{g}_{\mathrm{phys}}$ be" through "so the stationary base has $a_0^{\mathrm{phys}}=0$." with:

   ```markdown
   let $\mathbf{g}_{\mathrm{phys}}=(0,g)$ be spatial physical gravity in base-frame coordinates: zero angular
   part, then the linear part $g$ stored on `DynamicsLoads.gravity` (default $(0,-9.81,0)\,\mathrm{m\,s^{-2}}$
   with $+y$ upward). Set the algorithmic root acceleration to $a_0=-\mathbf{g}_{\mathrm{phys}}$. Each $a_i$ is
   expressed in body frame $i$, so gravity must be re-expressed in that frame before it is added back. Let $E_i$
   be the rotation taking base-frame components to body-$i$ components and
   $\mathbf{g}^{(i)}_{\mathrm{phys}}=(0,E_i g)$; equivalently
   $\mathbf{g}^{(i)}_{\mathrm{phys}}=X_i\,\mathbf{g}^{(\lambda(i))}_{\mathrm{phys}}$ starting from
   $\mathbf{g}^{(0)}_{\mathrm{phys}}=\mathbf{g}_{\mathrm{phys}}$ at a fixed base. Physical spatial acceleration is
   $a_i^{\mathrm{phys}}=a_i+\mathbf{g}^{(i)}_{\mathrm{phys}}$ for a fixed root and a floating root, so the
   stationary base has $a_0^{\mathrm{phys}}=0$.
   ```

2. At `:330`, replace "with $a^{\mathrm{phys}}=a+\mathbf{g}_{\mathrm{phys}}$ for a fixed root and a floating root"
   with "with $a_i^{\mathrm{phys}}=a_i+\mathbf{g}^{(i)}_{\mathrm{phys}}$ for a fixed root and a floating root; a
   floating root's $a_0$ is in root-frame coordinates, so $E_0$ is the root orientation and is generally not the
   identity". In the same paragraph replace "$a_0^{\mathrm{phys}}=\mathbf{g}_{\mathrm{phys}}$, downward free fall"
   with "$a_0^{\mathrm{phys}}=\mathbf{g}^{(0)}_{\mathrm{phys}}$, downward free fall expressed in the root frame".
3. At `:363`, replace "$a_0^{\mathrm{phys}}=a_0+\mathbf{g}_{\mathrm{phys}}$" with
   "$a_0^{\mathrm{phys}}=a_0+\mathbf{g}^{(0)}_{\mathrm{phys}}$".
4. In `ch10_articulated_body_algorithm.tex:183`, replace the first sentence ("For a stationary base … to
   $a_0=(0,-g)$.") with the LaTeX form of the step 1 text. Use `\texttt{DynamicsLoads.gravity}` for the code name
   and typeset the relation as a numbered equation with `\label{eq:aba_physical_acceleration}`.
5. In the same `.tex` file, after the equation
   `\mathcal I_0^A a_0+p_0^A=0,\qquad a_0=-(\mathcal I_0^A)^{-1}p_0^A.` add the LaTeX form of the corrected `:330`
   paragraph, and after `\mathcal I_0^A a_0=w_0-p_0^A.` (label `eq:floating_base_accel`) add the LaTeX form of the
   corrected `:363` paragraph.
6. Add to `src/tools/articulated_body_examples.py` a function
   `physical_spatial_acceleration(tree: PreparedTree, loads: DynamicsLoads, result: ABAResult) -> Array` that
   propagates `offset[body] = tree.transform[body] @ (g6 if parent == -1 else offset[parent])` with
   `g6 = np.concatenate((np.zeros(3), gravity))` and returns `result.spatial_acceleration + offset`. Reuse
   `_loads` for validation. Black, 100 columns.
7. Update `tests/test_aba_fixed_base_gravity_contract.py`: replace the second and third `_REQUIRED` strings with
   `r"a_i^{\mathrm{phys}}=a_i+\mathbf{g}^{(i)}_{\mathrm{phys}}"` and
   `r"a_0^{\mathrm{phys}}=a_0+\mathbf{g}^{(0)}_{\mathrm{phys}}"`; add the two old strings to `_FORBIDDEN`; and
   parametrise the test over both the `.qmd` and the `.tex` path.
8. Run `python3 -m scripts.regenerate_claim_audit_evidence` (the chapter is bound in `data/trust/`), add a change
   fragment with `python3 shared_scripts/changes_fragment.py new --issue N --summary "..."`, and run the pre-push
   gate in `AGENTS.md`.

## Tests to Add

- `tests/test_articulated_body_chapter.py::test_physical_acceleration_of_hanging_link_at_rest_is_zero`:
  `cylinder_chain([1.0], [1.0], [-np.pi / 2], 0.025)`, zero velocity and torque; assert
  `physical_spatial_acceleration(...)` is zero to 1e-12 and that `spatial_acceleration[0] + (0,0,0,0,-9.81,0)`
  has norm 13.8734 ± 1e-3 (guards against reintroducing the unrotated rule).
- `…::test_physical_acceleration_offset_follows_tree_transforms`: three-link chain at angles (0.4, −0.7, 0.2);
  assert the offset of body 3 equals `X_3 @ X_2 @ X_1 @ g6` to 1e-12.
- The parametrised contract test from step 7.

## Acceptance Criteria

- [ ] Neither edition contains `a^{\mathrm{phys}}=a+\mathbf{g}_{\mathrm{phys}}` or
      `a_0^{\mathrm{phys}}=a_0+\mathbf{g}_{\mathrm{phys}}`.
- [ ] Both editions state `a_0=-\mathbf{g}_{\mathrm{phys}}` and the frame-indexed recovery.
- [ ] The hanging-link test returns zero physical acceleration.
- [ ] `python3 -m pytest tests/test_aba_fixed_base_gravity_contract.py tests/test_articulated_body_chapter.py`
      passes; coverage does not fall.
- [ ] Trust-ledger evidence regenerated and committed.

## Size and Dependencies

S. No dependency. AD-C-05 proposes a parity gate that would have caught the print lag.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
