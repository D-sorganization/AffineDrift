# Fleet Critic Review — AffineDrift (2026-12-11)

**Scope:** per the [Fleet Critic schedule](https://github.com/D-sorganization/Repository_Management/blob/main/docs/fleet-critic.md)
(AffineDrift, 2nd and 4th Friday), this pass reviews scientific claims merged
**after** the 2026-12-02 adversarial review (`docs/development/adversarial-review/2026-12-02/`,
PR #5931, merged 2026-12-05). That review read the bulk of the site; it did not
read the items below, which landed on or after its merge date. Tracking issue: #6040.

| Subject | Merged in | Files read |
| --- | --- | --- |
| GRF observability and loop-decoupling article (draft, unlinked) | #5970 | `articles/grf-observability-and-loop-decoupling.qmd` (all 352 lines), `tests/test_grf_observability_article.py` |
| GRF observability verification package | #5972 | `scripts/grf_observability/*.py`, `docs/development/grf-observability/nullspace-counts.json`, `tests/test_grf_observability_verification.py` |
| Zero-gravity ZTCF branch and shaft preload invariants | #6035 | `src/affine_control/golf_model.py` (diff and the touched methods), `tests/test_counterfactual_numerical_invariants.py` |
| Modal-pendulum Christoffel bias and omitted quartic term | #5965 | `src/tools/modal_pendulum_foreshortening.py` diff, `articles/theory-part4.qmd` diff |

## Executive Read

The GRF article is the strongest piece of new theory in the window. Its
row-block argument (`@eq-grf_row_blocks`) and the disjoint-support proof of
$\mathcal N_{\mathrm{lower}}\oplus\mathcal N_{\mathrm{upper}}$ are correct for
the stated model, and the article volunteers the right caveats (third closures,
bi-articular muscles, noise). Its own verification artifact even confirms the
subtle point that the direct sum is not an inertia-metric orthogonality
(`inertia_inner_product: -0.5`).

The weaknesses are at the boundary between the algebra and the golfer:

1. **The one-foot-plate row overstates what it delivers** and contradicts the
   repository's own verification artifact on whether any check remains (Medium).
2. **The headline counts assume bilateral, full-wrench, regular-configuration
   contact through the swing**, which fails exactly near impact (trail-heel lift,
   near-extended lead knee) (Medium).
3. **The #6035 "invariants" are mostly definitional**: the shaft preload energy
   never enters any counterfactual rollout, and two of six tests restate the
   function they test. The docstring's "removing gravity may only remove the
   gravitational load" holds pointwise, not along a trajectory (Medium).
4. **The article's evidence paragraph is stale and its strongest authority is an
   internal AI panel ID** (Low).
5. **"Compliance … still no ground-reaction signature" overgeneralizes** (Low).

See `weaknesses.md` for the catalog. No High-severity finding: nothing here
invalidates a published conclusion, and the GRF article is still `draft: true`,
`draft-mode: unlinked`.

## Checked and Cleared

- **Modal pendulum omitted $C\eta^4$ pivot inertia (#5965).** The fix makes
  `velocity_bias` the exact Christoffel bias of the displayed mass matrix, so
  $v\cdot h=\tfrac12 v\cdot\dot M v$ holds by construction; dropping a velocity
  load with no matching mass derivative is the passivity-correct choice. Size of
  what is dropped, computed with the module's own constants
  (`omitted_quartic_pivot_coefficient()` $=0.0792$, retained
  $\tfrac13 A\eta^2$ with $A=0.222$): ratio $C\eta^4/(\tfrac13A\eta^2)$ is 0.3 %
  at $\eta=0.05$, 1.1 % at $\eta=0.1$, 4.3 % at $\eta=0.2$. For driver-shaft tip
  deflections of a few centimetres the truncation is immaterial. A one-line test
  pinning that bound would keep it that way; not filed as a weakness.

## Guiding Questions (Playbook)

- **Strongest version of the argument:** with exact motion and inertia, foot
  loads and grip loads are algebraically independent unknowns, and force plates
  close only the foot loop. That is correct and well proved.
- **Where I would attack anonymously:** the one-plate row ("removes all 6") and
  the use of address-pose contact counts for a dynamic swing.
- **Biomechanist:** trail-heel lift and lead-knee extension near impact change
  the contact model and the conditioning (Finding 2).
- **Control theorist:** the zero-gravity counterfactual is an intervention on a
  nonlinear flow; pointwise separability of $g(q)$ does not make the rollouts
  separable (Finding 3).
- **Statistician:** one-plate inference gives zero degrees of freedom for error
  detection on equalities; the reported "0 unknowns left" hides an error budget
  equal to the whole-body residual (Finding 1).
- **Relax one assumption:** drop bilateral contact on the trail foot and the
  lower-loop count is no longer 6 (3) (Finding 2).

## Gate Audit

Documentation only. No source, config, workflow, or `data/trust/*.json`-bound
file is touched, so no trust regeneration is needed. Quantities quoted above
were computed in this session from the repository modules at `6318c6737`.
