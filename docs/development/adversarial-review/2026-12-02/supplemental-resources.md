# Supplemental Resources and Learning-Path Review

Review date: 2026-12-02. This supplementary source review expands the primary
reports into research-review landing pages and four technical learning paths.
It contains no new confirmed mathematical or scientific defect. That outcome
is bounded by the review depth and external-source limitations below.

## Sources Examined

| Source | Depth and Technical Focus |
|---|---|
| `resources/research-review-baseball-pitching.qmd` | Full 54-line page: transfer of throwing evidence to golf, measurement versus analogy. |
| `resources/research-review-induced-acceleration-analysis.qmd` | Full 59-line page, plus its complete shared attribution contract: coordinates, force partitions, residual allocation, contact and solver qualification. |
| `resources/research-review-interaction-forces.qmd` | Full 87-line page: scope of sequencing and hand-path-force interpretation; reported 76-golfer association. |
| `resources/research-review-shaft-flexibility.qmd` | Full 65-line page: distinction between shaft measurements, simulation, and fitting claims. |
| `resources/learning-path-foundations.qmd` | Full 338-line source: prerequisite claims, planned mathematical topics, chapter routes, example practice tasks. |
| `resources/learning-path-control-theory.qmd` | Full 459-line source: feedback linearization, flatness, contraction, LQR, trajectory optimization and research-readiness claims. |
| `resources/learning-path-biomechanics.qmd` | Full 480-line source: muscle mechanics, inverse dynamics, internal models, EMG, control and study design. |
| `resources/learning-path-golf-science.qmd` | Full 385-line source: impact, aerodynamics, sequencing, shaft modeling, coaching and fitting inference boundaries. |
| `_includes/induced-acceleration-attribution-contract.qmd` | Complete included technical text and its coordinate/force-partition counterexamples. |
| `articles/intentional-constraint-collapse.qmd` | Full 201-line source: task stiffness, constrained dynamics, timing, variable stiffness and hypothesis scope. |
| `articles/slack-management-linked-systems.qmd` | Full 239-line source, concentrating on the linear superposition argument, unequal-lag counterexample, output-dependent rankings and synthetic evidence boundaries. |

“Full source” means the page text was read; it does not mean every external
resource, paper, software example, archive, or linked book was independently
verified. In particular the resources catalogs themselves, with thousands of
additional lines, were inventoried but not all read in this supplementary pass.

## Adversarial Checks That Survived

### Research-Review Pages Do Not Claim Completed Literature Validation

The pitching and shaft-flexibility pages explicitly call themselves source
collections or scaffolds. They warn against quantitative performance or
cross-sport generalization. A title beginning “Research Review” does not, by
itself, establish a false claim of a completed systematic review when the body
conspicuously discloses otherwise.

The interaction-force page distinguishes a reported hand-path-force association
from drift/control partitioning, individual muscle identification, metabolic
cost and bilateral load allocation. Its stated correlation `r=.96` was not
verified against the full primary paper in this pass. No contradictory source
was established, so this number is an external-source verification task, not
a confirmed inaccurate quotation.

### Induced-Acceleration Attribution Is Explicitly Model-Conditioned

The included attribution contract requires the model, coordinates, frames,
measurement assumptions, force partition, residual policy, engine, contact mode
and solver evidence. Its constant-coordinate transformation is consistent:
with `q=T*z`, `M_z=T^T M_q T`, `Q_z=T^T Q_q`, and invertible constant T,
`T M_z^{-1} Q_z = M_q^{-1} Q_q`. Its residual-allocation example preserves
`Q_A + Q_B` while changing individual attributed terms. These correctly refute
unique componentwise attribution without denying total force balance.

### The Learning Paths Primarily State Curriculum Goals

Lists such as “verify contraction,” “design a feedback linearizing controller,”
or “compute optimal swing strategy” are assignments, not theorem statements that
every nonlinear model is contracting, exactly feedback linearizable, or globally
optimizable. This review did not count those bare assignments as such overclaims.
The golf and biomechanics paths expressly distinguish the proximal–distal study's
model results from participant-level human validation and universal prescriptions.
Vendor fitting documents are explicitly labeled claims requiring cross-checks.

The paths' time budgets and claims of eventual proficiency are uncalibrated
pedagogical estimates. They should not be cited as measured educational outcomes,
but no such measurement claim was found. Edition-specific textbook chapter
mappings and external playlist positions still need direct primary-source checks.
The statement in the foundations path that the first five linear-algebra videos
reach eigenvectors is a candidate navigation correction; the exact playlist order
was not retrieved here, so it is not elevated to a confirmed technical finding.

### Impedance Is Distinguished From a Kinematic Lock

`articles/intentional-constraint-collapse.qmd` correctly conditions
`C_y = J K_q^{-1} J^T` on an unloaded equilibrium, positive-definite joint
stiffness and no additional constraints. It requires full row rank before
inverting task compliance and square nonsingular J before using inverse-Jacobian
stiffness transport. The example `J=[1,1]`, `K_q=diag(2,3)` gives compliance
`5/6`, unchanged kinematic rank and a tenfold compliance reduction under tenfold
stiffness. The constrained input map is the standard Schur-complement map under
independent constraint rows. Its variable-stiffness energy derivative retains
`(1/2) kdot e^2`; it does not claim cost-free locking or prove a human stiffness
pulse from these identities.

### Unequal Channel Lags Can Mimic a Slack Effect

The slack-management page gives the net-torque difference
`14*(exp(-t/.018)-exp(-t/.036))` N m. Differentiating yields a stationary
point at `t=.036*ln(2)` seconds. The exponentials there are `1/4` and `1/2`,
so the difference is `-3.5` N m as stated. This directly supports the page's
warning that a program difference alone does not identify a dead zone.
A smooth stiffening element is explicitly distinguished from a zero-transmission
gap, and the comparison does not equate equal milliradian softening/gap parameters
as equal physical slack. Output-dependent program rankings are appropriately
separated from a demonstrated golfer benefit.

## Follow-Up Questions and Publication Boundaries

1. **Video-based inverse dynamics:**
   `resources/learning-path-biomechanics.qmd:122` assigns computing joint torques
   from video. The same module lists inertial parameters and external ground
   loads, so this is not a demonstrated assertion that video alone identifies
   all loads. A better exercise specification would nevertheless declare the
   planar/spatial observation assumptions, mass properties and measured or
   prescribed external wrenches before asking for torque estimates. Otherwise
   students may silently substitute an unconstrained fixed-base model for a
   human/contact problem. This is a teaching clarification, not a new confirmed
   mechanics error.
2. **Safe interpretation of learning exercises:** The control path asks learners
   to design controllers for underactuated systems, but exact feedback
   linearization and flatness require system-specific conditions. Future worked
   exercises should include an explicit failed-condition case and local/domain
   limitations. The curriculum bullet alone is insufficient evidence of a false
   universal theorem.
3. **Slack publication status:** The slack-management article's body explicitly
   says it is a draft and must not be published before issue #5135 clears. Its
   frontmatter declares `status: experimental` without `draft: true`; it falls
   under the broad article render pattern. Whether the gate was later cleared,
   or a separate publication filter withholds it, was not established in this
   lane. This is a publication-state question for the primary inventory/governance
   reviewer, not evidence that a scientific numerical claim is false.
4. **Full-rank sensitivity is local:** The slack page correctly introduces its
   source study as having full-rank *local* sensitivity matrices. Its following
   plain-language statement that parameters can be estimated “if the class is
   already known” should be read locally; finite-noise precision and global
   uniqueness still require additional diagnostics. No numerical condition or
   recovery claim was independently re-run here.
5. **Research-review source authentication:** A future citation pass should inspect
   primary papers, sample definitions, force conventions and original statistics,
   rather than treating Scholar searches or a directory listing as entailment
   evidence. The pages' own warnings already acknowledge much of that work.

## Relationship to Other Reports

The separate biomechanics report records six bounded findings and selected
Physics of Golf muscle/neural checks. Independent re-review of the geometry and
golf-physics reports confirmed their principal ZVCF-reset and flat-face gear-effect
counterexamples; that feedback was sent to the integrating reviewer. Those findings
are not duplicated or counted again here. BIO-02 was refined to medium severity
and explicitly framed as missing nuisance-prior/local-Gaussian assumptions; its
formula is valid under the restricted unpenalized-nuisance setting.

## Explicit Limitations

No external literature or textbook full text was newly retrieved in this pass.
No claim is made that all named reading assignments point at the correct edition,
that suggested hours are achievable, or that the curriculum is empirically tested.
No new application code, tests, figures or teaching sources were changed. The
simple lag and compliance calculations above were checked algebraically; this
supplement did not run the full slack-data generator, biomechanics engines,
live website, or a physical experiment. Unsupported empirical requirements remain
open rather than being inferred from consistent source prose.
