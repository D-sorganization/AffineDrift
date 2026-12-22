# AD-G-07: Complete the Flexible-Pendulum Gravity Vector and Correct the Foreshortening Sign Comment

| Field                    | Value                                                                                                                        |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-G-07`                                                                                                                    |
| Severity                 | Low                                                                                                                          |
| Category                 | scientific-accuracy                                                                                                          |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                         |
| Independent Verification | Not independently re-verified                                                                                                |
| Domain                   | [AD-G](../domains/AD-G.md) — Core Theory Articles: Affine Decomposition, Drift/Control, ZTCF/ZVCF, Superposition, Null Space |
| Suggested Issue Template | correction                                                                                                                   |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                                   |
| Size                     | S                                                                                                                            |
| Suggested Assignee       | Low-level agent                                                                                                              |
| Wave                     | 3                                                                                                                            |
| Depends On               | None                                                                                                                         |
| Related                  | None                                                                                                                         |
| Shares Files With        | `AD-B-03`, `AD-G-01`, `AD-G-02`, `AD-M-06`, `AD-M-17`                                                                        |
| Owner Decision Needed    | No                                                                                                                           |
| Prior Coverage           | overlaps TH-02 (fixed in code and in the velocity-bias terms; this residue remains in the text)                              |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                               |

## Locations

- `articles/affine-nature-golf-swing.qmd` (lines 1216-1243)
- `articles/drifter-manifesto.qmd` (lines 1133-1160)
- `articles/theory-part4.qmd` (lines 283, 290)

## Problem

After the TH-01/TH-02 corrections the potential is stated as `U = g[P(1−cos θ) + Qη sin θ] + ½kη² + U_axial(θ,η)`, but the block equation introduced with "Euler–Lagrange gives" omits the gradient of `U_axial`. The next paragraph then defines `h` as "all displayed non-acceleration terms" and asserts the energy check `Ė = θ̇u − cη̇²` with `E = T + U`. With the displayed `h` that check fails at first order in η. Separately, line 283 says foreshortening is "lowering distributed mass height"; for the stated hanging placement it raises it.

## Evidence

`articles/theory-part4.qmd:283`: "…$U_{\mathrm{axial}}$ collects the $O(\eta^2)$ axial gravity correction from foreshortening (lowering distributed mass height). … With modal damping $c\dot\eta$, Euler–Lagrange gives"

`articles/theory-part4.qmd:290`: `&+\begin{bmatrix}g(P\sin\theta+Q\eta\cos\theta)\\gQ\sin\theta+k\eta+c\dot\eta\end{bmatrix}`

`:305`: "With $h$ equal to all displayed non-acceleration terms," and `:312`: "The energy check is $\dot E=\dot\theta u-c\dot\eta^2$, where $E=T+U$."

Reproduction (`../evidence/AD-G/modal_check.py.txt`; state θ = 0.4, η = 0.03, θ̇ = 3.0, η̇ = −0.7, u = 1.3; `E` uses the repository's full quadrature potential):

```text
theta=0.0: U_axial (code) = 1.217331818e-03  analytic +g*cos(th)*kappa*eta^2 = 1.217331818e-03
theta=0.4: U_axial (code) = 1.121236854e-03  analytic +g*cos(th)*kappa*eta^2 = 1.121236854e-03
gradient displayed in eq-pendulum_flex_block: [ 1.135717219 75.904112565]  code gradient: [ 1.135243171 75.978861687]  diff: [-0.000474048  0.074749121]
analytic U_axial gradient: [-0.000474051  0.074749124]
dE/dt (FD): 3.5079999884946034  theta_dot*u - c*eta_dot^2: 3.5080000000000005
displayed-block dE/dt: 3.4542534574910633  expected: 3.5080000000000005  residual: -0.05374654250893718
```

## Why It Is Wrong

With placement `p = R(θ)[φη; −(s − u_ax)]`, `u_ax = 2s³η²/(3L⁴)`, a point's height is `−(s − u_ax)cos θ + φη sin θ`. Hence

`U_axial = +g cos θ · κ_g η²`, `κ_g = μ/6 + 2m_H/(3L)`,

which is positive for a hanging pendulum (mass is raised), and

`∂U_axial/∂θ = −g κ_g η² sin θ`, `∂U_axial/∂η = 2 g κ_g η cos θ`.

The η-row term is first order in η, the same order as the retained `(A/3)η θ̇²` and `Qη cos θ` terms, so it cannot be dropped while claiming exact energy balance. The repository's own `gradient()` includes it (matches the analytic gradient to 3e-9 above). Refutation attempt: `@eq-eta_planar` does add "+⋯" and says the ellipsis is the axial gravity correction, so the lower equation is honest; the block equation and the `h`/energy sentences are not.

## Impact

Small numerically (0.1 % of the η-row load, 1.5 % of `Ė` at the test state) but the article states an exact identity that its displayed equation does not satisfy, in the very passage that was rewritten to fix a power-balance error. Three copies of the passage exist.

## Fix Specification

1. `theory-part4.qmd:283`: replace "(lowering distributed mass height)" with "(foreshortening raises the mass of a hanging pendulum): $U_{\mathrm{axial}}=g\,\kappa_g\,\eta^2\cos\theta$ with $\kappa_g=\mu/6+2m_H/(3L)$".
2. In `@eq-pendulum_flex_block` (all three files) change the gravity vector to
   `\begin{bmatrix}g(P\sin\theta+Q\eta\cos\theta)-g\kappa_g\eta^2\sin\theta\\gQ\sin\theta+2g\kappa_g\eta\cos\theta+k\eta+c\dot\eta\end{bmatrix}`.
3. In `@eq-eta_planar` (all three files) replace `+\cdots` by `-2g\kappa_g\eta\cos\theta` and delete "where the ellipsis denotes the axial gravity correction from $U_{\mathrm{axial}}$".
4. Add the `κ_g` definition to the two monograph copies (they lack the parenthetical).
5. Prefer moving the passage into one `_includes/` fragment used by all three files so the next correction cannot desynchronise them.

## Tests to Add

- `tests/test_modal_pendulum_foreshortening.py::test_axial_gravity_gradient_closed_form` — for (θ, η) ∈ {(0, 0.03), (0.4, 0.03), (1.1, −0.02)}: `gradient(θ, η)` equals `[g(P sin θ + Qη cos θ) − gκ_gη² sin θ, gQ sin θ + kη + 2gκ_gη cos θ]` within 1e-6 (closed form above; current code value at (0.4, 0.03) is [1.135243171, 75.978861687]).
- `…::test_axial_potential_is_positive_when_hanging` — `potential(0, 0.03) − potential(0, 0) − ½k·0.03²` equals `g κ_g 0.03²` = 1.217331818e-03 within 1e-9.
- A text test asserting the three `.qmd` files contain `2g\kappa_g\eta\cos\theta` and not `lowering distributed mass`.

## Acceptance Criteria

- [ ] The displayed block equation, the lower equation and the stated `U` are mutually consistent (Euler–Lagrange of the stated `T` and `U`).
- [ ] The three copies are identical (or one include).
- [ ] New closed-form tests pass without changing any tolerance.

## Size and Dependencies

S. Independent.

## Reproduction Scripts

- [`modal_check.py.txt`](../evidence/AD-G/modal_check.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
