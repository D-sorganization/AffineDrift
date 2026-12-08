# Lay Companion Biomechanics Coverage Supplement

## Scope And Result

Full source reading of all 15 chapters 16–30 of the published lay companion, including equations, tables, captions, laboratories, caveats and pinned-provider links. The website wrapper includes these chapters; their exclusion as standalone build inputs does not exclude their content from publication. No additional confirmed technical defect was established in this supplement. This is substantive coverage, not certification of every linked study or provider numerical claim.

## Exact Reviewed Inventory

| Source Under `articles/proximal_distal_companion/chapters/` | Lines Read | Depth |
|---|---:|---|
| `ch16_ground_conversation.qmd` | 455 | Full source |
| `ch17_moving_base.qmd` | 354 | Full source |
| `ch18_forward_model.qmd` | 340 | Full source |
| `ch19_model_ladder.qmd` | 409 | Full source |
| `ch20_plane_to_space.qmd` | 456 | Full source |
| `ch21_sensitivity_identifiability.qmd` | 347 | Full source |
| `ch22_timing_state_question.qmd` | 304 | Full source |
| `ch23_robustly_fast.qmd` | 361 | Full source |
| `ch24_measured_golfers.qmd` | 289 | Full source |
| `ch25_biological_ambiguity.qmd` | 373 | Full source |
| `ch26_experiment_can_say_no.qmd` | 352 | Full source |
| `ch27_open_evidence.qmd` | 298 | Full source |
| `ch28_practical_synthesis.qmd` | 348 | Full source |
| `ch29_whole_swing_ledger.qmd` | 423 | Full source |
| `ch30_curiosity_and_review.qmd` | 724 | Full source |

## Adversarial Checks And Retained Boundaries

- Chapters 16–20 distinguish prescribed support from finite-mass response, matched force from matched work, shared contact code from independent contact validation, and Jacobian rank from geometrical closure. Their engineering-case counts and short-horizon outcomes are explicitly qualified. The historical zero-velocity/control reaction reset is named as a pinned study protocol; this passage is not evidence that canonical site ZVCF contains gravity.
- Chapter 18 mass-metric projection example checked analytically: for `M=diag(2,1)`, velocity `(3,-1)` and constraint `v1+v2=0`, projection is `(7/3,-7/3)` and kinetic-energy loss is4/3J. Moving-constraint reaction power is correctly retained rather than presumed zero.
- Chapter 20 moment-axis uncertainty bound follows Cauchy–Schwarz and unit-vector chord length `2sin(theta/2)`. The moment `(1,0,-.01)` changes projected sign after a one-degree tilt toward positive x. Wrench representation invariance is explicitly restricted to the same observer; translating observers can change power.
- Chapter 21 distinguishes regression sensitivity from a local Jacobian, and first-order rank deficiency from universal nonlinear nonidentifiability. The sum/difference estimator covariance is correct. Profiling `(10-p1-p2)^2+(2-p1+p2)^2/4` gives `p2=7.6-.6p1` and `.8(p1-6)^2`; a fixed-nuisance slice is explicitly rejected. The spatial two-point-force wrench rank5/nullity1 is distinguished from a complete two-wrench rank6/nullity6 map.
- Chapter 22 first-order response values checked:35ms time constant gives76.9ms10–90% rise; transition−5to15Nm crosses zero after10.07ms. Event sensitivity explicitly requires the same transverse crossing, with grazing/missing events separately retained. Physical-time Jacobian is included when integrating phase plots. Future actual impact is correctly unavailable to a real-time policy.
- Chapter 23 quantile/CVaR/chance-constraint distinctions are correct: equal losses0,0,0,10 have50%CVaR5; two90% marginal successes can have80% joint success. Six-case interpolated tails are not golfer-population guarantees, finite candidate nondominance is not a universal optimum, and squared-torque effort is not mechanical/metabolic energy.
- Chapters 24–26 separate directly sensed internal grip wrench from model-derived bilateral hand loads and then from anatomical allocation. Repeated-swing random-intercept variances, confounded-mediator example and equivalence-interval examples are internally correct. The text explicitly avoids interpreting a nonsignificant EMG association as equivalence or absence of force.
- Chapter 25 full-wrench allocations A/B both give `(0,100,0)N` and `(0,0,12)Nm`; at the declared rigid twist both produce236W, with individual powers−17/253W versus63/173W. The musculotendon sign `R=-dell/dq` and path-power sign are correct. Positive element stiffness does not imply positive generalized restoring stiffness; its geometric example correctly gives−.2Nm/rad. Tendon energy increment is.375J.
- Chapters 27–30 preserve artifact identity, computational reproduction, independent verification and human validation as separate accomplishments. Source-pinned qualifications are not represented as fresh executions. Energy-conserving wrong-stiffness oscillators correctly illustrate why balance closure cannot validate anatomy. The zero-dead-zone comparison is restricted to its error-impulse metric; it does not assert identical internal histories or eliminated actuator delay. The advanced biological effect is explicitly described as unconverged in magnitude.
- Chapters 28–30 rigid-point wrench-power transport, equal-energy/unequal-head-speed examples, bounded differential moment and baseline-work versus forward-energy counterfactual examples are algebraically consistent. In particular two1N forces on a1kg mass for1s give2J baseline energy, one-force removal gives.5J, so1.5J forward difference differs from1J removed baseline work.

## Coverage Limits

The full prose read does not newly reproduce the pinned provider dynamics, reconstruct every saved archive or independently verify participant counts, instruments and results against all external primary literature. The numerical/algebraic checks above are independent reasoning on the displayed examples, not new human evidence. Deployment rendering, frontend operation and accessibility were outside this supplement. Chapters01–15 are assigned to the physics reviewer and must be attributed to their separate report. Existing BIO/PBC/FDM/geometry findings are not multiplied into duplicate defects merely because related terms occur here.
