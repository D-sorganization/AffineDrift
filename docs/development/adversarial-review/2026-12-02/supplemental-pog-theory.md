# Physics of Golf Theory Chapters: Full Prose Completion

Review date: 2026-12-02. This supplement completes the prose coverage of the five chapters initially reviewed for principal mathematical claims in `theory.md`. The complete QMD sources were read, including explanations, qualifications, equations, code, worked answers, exercises, captions and source-level figure descriptions. No new numbered finding was established in this completion pass. This is an adversarial source review, not a proof certification or empirical validation.

## Exact Coverage

Paths are relative to `articles/The_Physics_of_Golf/quarto/`.

| File | Lines | Depth |
| --- | ---: | --- |
| `ch05_affine_structure.qmd` | 494 | Full read: state and port definitions, complete two-link inertia/bias, energy, free versus locked response, capacity ratio, input-origin dependence, reachability and optimal timing, worked answers |
| `ch06_zero_torque_counterfactual.qmd` | 390 | Full read: intervention contract, same-state versus branched differences, constrained reactions and outputs, numerical scope, ZVCF/static-bias distinction, two uniform rods, directional capacity, observability and causal limits |
| `ch07_constraint_forces.qmd` | 666 | Full read: holonomic/kinematic constraints, multiplier solve and rank, affine acceleration projection, moving-support power, physical body energy, compatible guide example, capture impulse, wrench frames, grip/ground interpretation, worked answers |
| `ch09_parallel_mechanisms.qmd` | 654 | Full read: graph and mobility counts, separated hand frames, distinct null spaces, actuation/reaction dependence, grasp rank, load sharing, COP/free moment, tissue states, constrained drift, singularity classifications and proposed experiments |
| `ch09b_passive_stabilization.qmd` | 416 | Full read: activated versus passive response, muscle-to-joint stiffness, task compliance, loaded-loop second variation, stability versus attraction, stiffness energy, UCM statistics and constrained optimization |
| **Total** | **2,620** | **Full source read** |

The two upstream implementation include files referenced by Chapters 6 and 7 are part of the separate global-include review. They are not counted as additional full-read lines here. Rendered figure pixels, every linked paper and companion code/test file were not exhaustively inspected in this prose completion. The existing principal-math checks remain recorded in `theory.md`; this supplement does not retroactively turn those earlier selective checks into full proof verification.

## Claims That Survived Challenge

### Affinity and Drift Do Not Carry the Claimed Physiological Conclusions Automatically

Chapter 5 expressly restricts the affine equality to a fixed state, includes the velocity block in full-state drift, distinguishes torque from excitation and coactivation, and derives both off-diagonal acceleration responses. Its examples are labeled manufactured. The drift/control ratio uses a declared admissible set, distinguishes a torque ball from a componentwise box, and rejects interpreting the ratio as work, skill or finite-horizon reachability. The discussion explicitly preserves input-origin dependence and the acceleration transformation term under nonlinear coordinates. These qualifications block several tempting but false objections to the chapter.

The scalar minimum-energy timing result is correctly limited to an unconstrained endpoint problem. It demonstrates early, constant or late optimal input depending on the system coefficient; the surrounding prose does not promote one timing schedule into a universal golf prescription.

### Counterfactuals Retain Their Model and Intervention Assumptions

Chapter 6 distinguishes pointwise, stitched, forward and branched constructions; states that the full model is affine only when its internal-state equations are affine in the selected input; and retains activation/tendon/contact histories where declared. It does not equate separated-branch acceleration differences with the same-state input operand. Its ZVCF definition removes gravity from the control operand while separately preserving the complete static bias, including elastic and internal-state terms. Thus the mismatch identified elsewhere in Geometry of Motion is not present in this chapter's defining equations.

The fixture discussion explicitly identifies the current rigid-only version and the unsupported historical mixed-inertia version. It does not claim that the analytical two-rod example supplies a registered simulator, second-engine verification or physiological identification. The finite-horizon double-integrator bound states the conditions under which it is attained and warns that a final-velocity constraint changes the problem.

### Constraint Reactions, Body Energy and Contact Feasibility Are Kept Distinct

Chapter 7 includes the complete time-dependent constraint curvature term and counts the free acceleration once. It identifies reaction covectors rather than treating forces and velocities as identical Euclidean objects. Its zero-power statement is expressly about a compatible stationary ideal constraint on a declared whole system. The chapter separately accounts for segment interface powers, moving supports, dissipative capture and active joint moments.

The world-orientation guide is clearly distinguished from a relative wrist lock and from the ordinary hinge that keeps links attached. Equal-and-opposite generalized coordinate powers are not called arm-to-club energy transfer. Capture of an incompatible incoming velocity is modeled as an inelastic impulse with an explicit kinetic-energy loss, rather than being justified by the smooth zero-power theorem. Grip and ground examples preserve load, measurement and physiological limitations.

### Mobility, Null Spaces and Force Sharing Are Not Conflated

Chapter 9 correctly separates graph cycles from the pelvis–spine–thorax path; qualifies the generic Gruebler count by constraint independence; and distinguishes passive rod spins from platform motion in its fixed-length SPS example. Spatial hand offsets, full rigid-pose closure and the two-arm count are explicit. Constraint velocity freedom, task freedom, grasp internal loads and redundant multiplier coordinates are distinct spaces.

Its two-load reaction example correctly preserves acceleration while changing the reaction. The point-force grasp map is rank five for two distinct contacts, whereas unrestricted full-wrench contacts have a rank-six resultant map and six load-sharing parameters. COP and free moment are separated with the proper reference-point convention. Neither loop count nor a measured net wrench is promoted into a unique muscle allocation or energy-source claim.

### Stiffness Analysis Includes Geometry, Activation and Energy

Chapter 9b derives restoring stiffness using the signed moment arm and includes both the material and geometric terms, under a stated quasistatic force-law assumption. It explicitly warns that a force–velocity law introduces additional derivatives during motion. The forward task compliance `J K_q^{-1} J^T` is not confused with the reverse pullback `J^T K_y J`.

The loaded-loop Hessian is taken from `U - lambda^T phi` with the multiplier convention fixed. Its circle example shows that an ambient positive Hessian can coexist with an unstable constrained equilibrium, without claiming a change in constraint rank. Potential minima, Lyapunov stability and attraction are distinguished; frozen-time stable eigenvalues are not used as a time-varying stability certificate. Scheduled stiffness/rest-position changes retain their energy terms. UCM variance per dimension uses a declared coordinate scale and is not called proof of passive mechanics or a neural algorithm.

## Additional Independent Checks

The following checks were executed in this completion pass with NumPy 2.3.5 and SciPy 1.17.0, independently of the published worked-answer implementations. They are finite consistency tests of specific equations, not validation of human parameters or every associated claim.

1. **Optimal timing, Chapter 5.** Numerically integrated the endpoint and squared-input cost for `u(t)=exp(a(1-t))/W_a`, with `W_a=integral_0^1 exp(2a(1-t))dt`. For `a=-2,0,2`, every endpoint was `1.0`; costs were respectively `4.074629441455095`, `1.0`, and `0.07462944145509619`, agreeing with `1/W_a` to floating-point precision. The analytic Cauchy–Schwarz argument establishes global optimality for this declared linear endpoint task; this numerical check only confirms its substitution.

2. **Loaded-loop stiffness, Chapter 9b.** Independently evaluated the exact restricted potential `U(theta)=50(cos(theta)-a)^2+20 sin(theta)^2` on the unit circle. Centered second differences at zero with angular step `1e-4` gave `20.00000023372195` for `a=0.8` and `-9.999999761589606` for `a=0.5`, versus the predicted tangent stiffnesses `20` and `-10 N/m` at radius one metre. This checks the sign of the preload correction without relying on ambient Hessian projection alone.

3. **Two-point grasp rank, Chapter 9.** Built the independent wrench matrix `G=[[skew(r_L),skew(r_R)],[I,I]]` for distinct points `(0.2,0.3,-0.1)` and `(-0.1,0.2,0.4)`. Its rank was five. The equal-opposite joining-line force pair had resultant-wrench residual `1.4304896245381992e-17`, confirming the claimed one-dimensional null family. This does not assert that arbitrary algebraic contact forces satisfy friction or hand capacity.

4. **COP/free moment, Chapter 9.** Constructed the wrench directly from `M=r cross F + 5 e_z` with `F=(20,30,800) N` and `r=(0.2,-0.1,0) m`. The displayed formulas recovered COP `(0.2,-0.1) m` and free moment `5 N m`; the plate-origin yaw moment is `13 N m`, as stated.

5. **Constraint signs across chapters.** The independent 100-system projector/force-balance checks in `supplemental-gom-completion.md` apply to the identical Schur-complement algebra used here. Those checks retained a nonzero acceleration-constraint offset, and therefore would not pass merely by projecting acceleration into the tangent-velocity space. They do not substitute for checking each chapter's separately reported integrated trajectory.

## Outcome and Remaining Limits

The full prose adds meaningful scope restrictions rather than additional confirmed overclaims in these five chapters. No new finding is counted. This result does not clear the entire Physics of Golf book: other chapters, evidence attribution, implementation includes, rendering and edition parity have separate review records. In particular, correctly qualified toy mechanics and consistent algebra remain distinct from experimental validation of golf physiology or coaching outcomes.
