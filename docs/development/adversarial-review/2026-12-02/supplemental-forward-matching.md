# Supplemental Forward-Matching and Atlas Review

Review date: 2026-12-02. This extends the biomechanics report into the later
forward-matching manuscript, the proximal–distal atlas and the model-workbench
guide. It records one new bounded notation/condition finding. No application,
teaching, generated atlas, or evidence-authority source was edited.

## FDM-01: A General Feedback Gain Is Not Positive Semidefinite

**Severity:** Medium. **Confidence:** High. **Location:**
`articles/forward_dynamics_matching/22_learning_tracking.qmd:17`.

The general state-feedback law is given as
`u_t = ubar_t - K_t (x_t - xbar_t)` with `K_t >= 0` in positive-semidefinite
matrix notation, qualified by “in the stabilizing sense.” There is no standard
positive-semidefinite ordering for a rectangular state-feedback gain. For n
states and m inputs, K has shape `m x n`, not generally square. Even a symmetric
positive gain in a square special case is not by itself a stability condition.
The phrase “in the stabilizing sense” does not supply the missing plant-specific
closed-loop condition.

**Independent reproduction:** For the continuous double integrator,

```text
A = [[0, 1], [0, 0]], B = [[0], [1]], K = [[1, sqrt(3)]].
```

The stabilizing K is `1 x 2`, so `K >= 0` in the displayed matrix ordering is
undefined. Direct NumPy eigenvalue evaluation during this review returned poles
`-0.8660254 +/- 0.5i` for `A-BK`. For a scalar counterexample to positive gain
being sufficient, `A=2`, `B=1`, `K=1` gives unstable continuous pole `+1`.
For the chapter's discrete-time formulation, `A_d=2`, `B_d=1`, `K=0.5`
is positive yet gives closed-loop multiplier `1.5`, also unstable.

**Correction:** State `K_t in R^(m x n)` and require stability of the appropriate
closed-loop linearization. For LTI continuous dynamics that means `A-BK` Hurwitz;
for discrete dynamics `A_d-B_dK` must be Schur stable. For a time-varying trajectory,
use a suitable transition/finite-horizon analysis rather than claiming that
pointwise gain sign or frozen eigenvalues alone proves stability. If the intended
object is an LQR value/cost matrix, reserve positive-semidefinite notation for P
or Q and derive the gain with its actual dimensions.

This is a source exposition defect; no claim is made that an upstream controller
implements the invalid positivity test. The chapter's later warnings about model,
constraints and convergence remain appropriate.

## Coverage Ledger

| Source | Review Depth |
|---|---|
| `forward_dynamics_matching/15_identifiability.qmd` | Substantial prior-lane read: structural versus practical identification, pendulum scale symmetry, sensitivity rank and solution sketches; not a new literature verification. |
| `forward_dynamics_matching/16_dimensions.qmd` | Full 94-line source: physical parameter versus topology/latent dimension, inertia realizability, arbitrary-control confounding and constant-rank coordinate dimension. |
| `forward_dynamics_matching/17_sparse_discovery.qmd` | Full 96-line source: library-dependent sparsity, scaling, derivative noise, damping/feedback confounding, hybrid regimes and residual discovery. |
| `forward_dynamics_matching/19_research_synthesis.qmd` | Full 129-line source, read in opening/tail sections: gap taxonomy, proposal status, data/prior separation, control representation and native replay. |
| `forward_dynamics_matching/20_latent_dynamics.qmd` | Full 99-line source: realization ambiguity, activation lag, memory, subject alignment, solver and event scope. |
| `forward_dynamics_matching/21_experimental_design.qmd` | Opening and final sections covering the 108-line page: local information, candidate separation, grouped splits, sequential design, stopping and uncertainty. External citations not retrieved. |
| `forward_dynamics_matching/22_learning_tracking.qmd` | Full 87-line source: imitation, feedback, ILC, information available to policies, replay and validation. Produces FDM-01. |
| `forward_dynamics_matching/23_software_contracts.qmd` | Full 91-line source, including separately retrieved middle section: typed boundaries, test layers, contracts, variable dimension and endpoint grids. |
| `forward_dynamics_matching/24_references.qmd` | Source/identity/status passages inspected; primary full texts and current endpoint responses not independently checked. |
| `forward_dynamics_matching/25_maintenance.qmd` | Substantial text read from benchmark protocol through stopping rules; checks focus on reproducibility versus validity, group-level resampling, qualification and fair comparison. |
| `forward_dynamics_matching/26_neural_proposals.qmd` | Full 151-line source, with separate final-section read: forward versus inverse maps, CVAE ELBO, bounded proposals, value/gradient mismatch and total-cost amortization. |
| `forward_dynamics_matching/27_runtime_reference.qmd` | Full 250-line source: gates, historical rejected candidates, objective, contact law, control layouts, gradients and immutable-source scope. Runtime constants not independently checked against every pinned provider module. |
| `articles/proximal-distal-falsification-atlas.qmd` | Full 202-line source: wrench equivalence, coordinate metrics, source versus editorial statuses, endpoint matching, support power and limited falsifiers. |
| `articles/_generated/proximal-distal-falsification-atlas.qmd` | All six generated cards read after stripping HTML; generation check executed. |
| `articles/proximal-distal-model-workbench.qmd` | Full 356-line guide in opening, equation, workflow and diagnostic sections; sampled equations checked algebraically. No desktop or web simulator session launched. |

All forward-matching filenames above are below `articles/`.

## Technical Checks That Did Not Produce New Findings

- **Library and control confounding:** Chapter 17's example
  `I*qddot+b*qdot=u=-k*qdot` leaves only `b+k` in the motion equation. The text
  correctly refuses to identify separate damping and unmeasured feedback from it.
- **Latent realization:** An invertible latent coordinate transformation changes
  its vector field by the chain rule and its decoder by composition; predictions
  remain unchanged. Chapter 20 does not claim that an inferred latent size is
  anatomical dimension. A first-order activation state explains why instantaneous
  `(q,qdot,u)` generally omits memory.
- **Inverse averaging:** Chapter 26's `y=theta^2`, `y=1` inverse solutions are
  `{-1,+1}`; their mean zero fails forward evaluation. Its warning is mathematically
  valid and does not prohibit a deterministic initializer with an explicit
  branch-selection policy.
- **Surrogate derivatives:** Differentiating
  `epsilon*sin(theta/epsilon^2)` gives `epsilon^-1*cos(theta/epsilon^2)`.
  Uniformly small value error therefore does not imply small derivative error.
  The chapter expressly calls this a mathematical counterexample rather than
  evidence of an actual network defect.
- **Amortization:** Chapter 26 includes rejected proposals, native polishing and
  replay in accelerated query cost. Its positive-saving break-even ratio is
  correct under the stated fixed-cost model. A measured universal speedup is
  expressly withheld.
- **Runtime contact signs:** With penetration increasing, `vn=-deltadot` is
  consistent with increased compressive damping in
  `fn=max(0,k*delta*(1+c*deltadot))`. The table does not by itself establish
  empirical contact validity or code parity. The viscous friction contribution
  changes effective friction beyond a pure fixed Coulomb bound; it should be
  read as the expressly stated regularized model, not a universal law.
- **Atlas force family:** Opposite 7 N changes at contacts `+/-0.2 m` along the
  contact line preserve the wrench; transverse changes give the stated 2.8 N m
  moment magnitude. Matching resultant force alone does not preserve moment.
- **Atlas metric change:** For `J^T=(1,1)`, `tau=(1,0)`, unweighted fitted force
  is `0.5`; after `S=diag(2,1)`, unweighted force is `4/5`; transformed residual
  metric `diag(1/4,1)` restores `0.5`. This is a valid example of changed implicit
  weighting, not a failure of virtual power.
- **Workbench distributed inertia:** Its definitions
  `Mc=m2+mc`, `s=(m2/2+mc)*L2`, `Jw=(m2/3+mc)*L2^2` produce the displayed
  relative-angle mass matrix and bias. At zero wrist speed, club angular speed
  2 rad/s, `m2=3`, `mc=1`, `L2=1`, kinetic energy is 4 J. The page correctly
  distinguishes a drift/control additivity residual from an external-work versus
  kinetic-energy residual and explicitly excludes automatic backend qualification.

## Executed Check and Its Meaning

Executed from the AffineDrift checkout:

```text
python3 scripts/generate_proximal_distal_falsification_atlas.py --check
Falsification atlas projection is current.
```

The generator loads the mapping, schema, claim summary, critique ledger, source
manifest and readiness library, then compares deterministic rendering with the
committed projection. Its successful check establishes a current projection
under those local authorities. It does not independently reproduce the imported
simulation, verify the original claim's truth, or supply missing human evidence.
The generated cards visibly preserve open critiques and unavailable qualified
workflow/release records; no false availability claim was established here.

## Limits and Next Verification

External papers on SINDy, neural ODEs, latent ODEs, Hamiltonian/Lagrangian networks,
RJMCMC and imitation were not newly retrieved or judged against full text. Existing
reference-access caveats cannot be treated as current endpoint tests, nor as proof
of broken references. No network checkpoint, training run, native engine fit,
provider acceptance implementation, or pinned Tools simulator was independently
reproduced in this supplementary lane. The upstream source tables are descriptions
of exact older revisions; differences from the current checkout alone would not
falsify them. Remaining work is a provider-pin audit of constants and code semantics,
full citation entailment, independent native replay and PDF/render parity.
