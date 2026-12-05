# Forward Matching Late-Chapter Completion Review

## Scope And Result

Completed full source reading of all four sources whose previous coverage was recorded as partial. Read every paragraph, equation, table, exercise, solution, reference-status statement and limitation. No additional confirmed technical finding was established. This supplement records reading depth; it does not newly qualify the manuscript's external engines, numerical receipts, references or deployment.

| Exact Source | Lines Read | Depth |
|---|---:|---|
| `articles/forward_dynamics_matching/15_identifiability.qmd` | 92 | Full source |
| `articles/forward_dynamics_matching/21_experimental_design.qmd` | 108 | Full source |
| `articles/forward_dynamics_matching/24_references.qmd` | 74 | Full source |
| `articles/forward_dynamics_matching/25_maintenance.qmd` | 81 | Full source |

Total: 355 source lines, including the long single-line prose and equations. No files besides this report were edited and no tests were repeated.

## Chapter 15: Identifiability

The sensitivity information `S.T R^-1 S` is a local approximation, explicitly qualified at line 29 rather than a proof of global uniqueness. The pendulum scaling argument at line 47 is correct: at zero input with fixed length/gravity, scaling mass and damping together leaves angle dynamics unchanged. An independently calibrated torque can identify the otherwise missing load scale under suitable excitation; an unknown torque gain restores the ambiguity. This is a symmetry of the stated equations, not a solver limitation.

The chapter distinguishes state observability, parameter identifiability and latent-coordinate representation. Counts of markers, independent constrained coordinates, latent states, active dictionary terms and parameters are not equated. Finite-difference directions are required to respect physical parameter constraints and scaling. Weakly identified parameters that do not affect the requested prediction are distinguished from parameters whose alternatives diverge under deployment inputs. No universal physical dimension is inferred merely because a larger latent network predicts better.

## Chapter 21: Experiment Design

The Mahalanobis candidate-separation score at lines 17–23 is mathematically consistent for a declared common covariance: it is nonnegative, vanishes for equal means, and is a heuristic separation criterion rather than a universal model-selection probability. Parameter uncertainty, nonlinearity, measured force scale, safe feasibility and nuisance calibration remain explicit limitations. The locked/weakly-free example requires adequate input and sensor evidence rather than interpreting any absence of motion as a rigid constraint.

The text separates grouped prediction splits, nested tuning, physical feasibility, hybrid-event quality and information criteria. At lines 54–58 it explicitly retains prior-scale dependence and candidate-set limitations. The unused-volume wording says marginal likelihood **can** penalize volume; it does not claim a parameter entirely absent from the likelihood automatically incurs a penalty. Sequential trial design records fatigue/adaptation and reference trials; stopping is tied to the claim rather than optimizer termination. These caveats prevent the broader false interpretations considered during review.

## Chapter 24: Reference Evidence

The ledger consistently distinguishes reference identity, endpoint retrieval, full-text inspection and actual claim support. It labels incomplete endpoint/full-text checks and historical API versions, including the network-stop boundary at line 13. It does not represent DOI identity as proof of scientific support. The chapter names exact source pins, separates historical stored results from fresh execution, and preserves diagnostic/rejected stages at line 61.

This reading did not independently open every primary article or rerun external links, so the ledger's claimed historical retrieval remains attributed manuscript provenance. Its own explicit access limitations are evidence limits, not new mathematical defects. Neither a paper's general method nor a source implementation is presented as validation of the proposed adaptive learner.

## Chapter 25: Benchmark Maintenance

The benchmark protocol separates optimization performance, held-out prediction and physical qualification. It requires exact integration/contact/objective/observation semantics, source/input/model hashes, candidate arrays, failed runs and termination reasons. Shared engine names are explicitly insufficient for parity. The illustrative training-versus-holdout example is labeled synthetic; it is not a measured engine ranking.

Uncertainty intervals are assigned to the relevant quantity rather than transferring marker-error confidence to mass/friction identification. At line 77, bootstrap units preserve trial/participant dependence and paired comparisons retain paired subjects. Proposed unified publication/receipt and adaptive-dimension benchmark capabilities remain proposals. Scientific review is explicitly separate from formatting gates, and immutable artifact identity is separate from computational agreement and model validity.

## Integration And Limits

This report completes these four prose reads alongside the earlier and later forward-matching supplements. Existing confirmed findings retain their originating evidence and severity. The previously proposed FDC01 exercise objection has been rejected in independent peer review: the exercise expressly discusses the affine force map **before inequalities and muscle dynamics** and recovery from six moments **alone**; adding nonnegative-force or capacity constraints changes that information set. No FDC01 finding is asserted here.

No new primary-literature systematic review, human validation, native-engine reproduction, external checkpoint benchmark, visual render acceptance or website deployment was performed in this completion pass. Positive source checks establish internal consistency within the displayed assumptions, not empirical truth for a golfer.
