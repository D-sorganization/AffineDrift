# Terminology Decision Record

## Status and Scope

**Status:** Ratified for AffineDrift and the conforming UpstreamDrift research
profile under AffineDrift epic #3834.

This record resolves the seven semantic decisions identified by the repository
audit. `NOTATION.md` is the normative definition. This record preserves the
reasoning, rejected alternatives, migration rules, and falsification
boundaries.

## Decision 7: One Canonical Home

**DECISION:** `NOTATION.md` is the single normative home for published
control-affine terminology. Articles may explain or specialize a definition,
but may not declare an incompatible local definition canonical. Code and data
schemas must identify the construction they implement.

**Reasoning:** A blocklist or a self-declaring article cannot close the loop
between a term, its mathematical type, and CI. The authority therefore exposes
a machine-readable table that the positive terminology gate parses.

## Decision 2: Complete Effective-Plant Drift

**DECISION:** Drift is the complete autonomous vector field of the declared
effective plant. It includes all retained state-dependent inertial,
gravitational, elastic, dissipative, shaft, and compatible constraint/contact
terms. Reduced inventories are named model specializations.

**Energy consequence:** A ZTCF trajectory conserves mechanical energy only
when the declared drift is conservative, unforced, time invariant, and free of
dissipation and nonconservative contact work. With damping or drag,
$\dot E\leq0$ only when the retained dissipative law guarantees that sign.

**Rejected:** Defining drift globally as Coriolis plus gravity. That definition
silently excludes features that the flexible and biological models retain.

## Decision 1: Preserve the Four-Construction ZTCF Family

**DECISION:** Retain pointwise sample, stitched pointwise trace, forward
trajectory, and achieved-state branched trajectory. Require the construction
qualifier on first use.

**Reasoning:** These constructions answer different questions and are already
implemented. Narrowing ZTCF to trajectory-only would hide valuable pointwise
attribution instead of making its limitations explicit.

**Boundary:** Only forward and branched constructions test persistence after
control removal. Pointwise and stitched constructions support same-state
attribution only.

## Decision 3: Zero Declared Control Is Not No Muscle

**DECISION:** ZTCF zeros the declared applied generalized-control channel while
holding the declared effective plant fixed. It does not imply zero muscle
activation, EMG, co-contraction, reflex activity, or biological effort.

**Reasoning:** Impedance can remain in a frozen effective plant and biological
activation is not identifiable from generalized mechanics alone.

## Decision 4: ZVCF Is the Control Acceleration (Canonical `zvcf/2`, ADR-0062)

**DECISION:** At a fixed state $(q,v)$, declared internal state, active
constraint/contact branch, and frozen parameters, **canonical ZVCF (`zvcf/2`)**
is the **control** acceleration mapped through the constrained acceleration
operator $H = M^{-1} P_c = M^{-1} - M^{-1} J^{\mathsf T} W^+ J M^{-1}$
(with $W = J M^{-1} J^{\mathsf T}$, $P_c = I - J^{\mathsf T} W^+ J M^{-1}$,
and Moore–Penrose pseudo-inverse $W^+$):

$$
a_{\mathrm{ZVCF}}(q,v,\tau) = a(q,v,\tau) - a(q,v,0) = H B(q)\tau = M^{-1} P_c B(q)\tau,
$$

which reduces to $M(q)^{-1} B(q)\tau$ (or $M(q)^{-1}\tau$ for $B=I$) when
unconstrained. **ZTCF (`ztcf/1`)** names the **drift** acceleration at
$\tau=0$ carrying all autonomous terms strictly once—gravity $H(-g)$,
Coriolis/centrifugal $H(-Cv)$, elastic/shaft recoil $H(-k(q))$, viscous
damping $H(-Dv)$, preload $Hp$, Baumgarte stabilization
$-M^{-1} J^{\mathsf T} W^+\beta$, and constraint curvature
$-M^{-1} J^{\mathsf T} W^+\dot J v$:

$$
a_{\mathrm{ZTCF}}(q,v) = a(q,v,0) = H f_0(q,v) - M^{-1} J^{\mathsf T} W^+(\dot J v + \beta),
\qquad
f_0(q,v) = -C(q,v)v - g(q) - k(q) - D(q)v + p.
$$

At that fixed state only, $a_{\mathrm{full}} = a_{\mathrm{ZTCF}} + a_{\mathrm{ZVCF}}$
holds to machine precision with zero double-counting. Integrated counterfactual
trajectories do not generally superpose.

**Evaluation rule (TH-04):** Zeroing velocity and turning off gravity does
**not** isolate `zvcf/2` when elastic recoil $k(q)$, preload $p$, or active
constraints are present; evaluate canonical ZVCF via direct operator $H B \tau$
or same-branch difference $a(q,v,\tau) - a(q,v,0)$.

**Versioned identifiers and migration (ADR-0062, supersedes UD #11553):**
Static zero-velocity zero-torque acceleration $a(q,0,0)$ is **`zvbl/1`**
(**zero-velocity baseline**); **`zvcf/1`** is its read-only legacy alias and
is never written by new code. Control-preserved zero-velocity evaluation
$a(q,0,\tau) = a_{\mathrm{ZVBL}} + a_{\mathrm{ZVCF}}$ is **`zvcp/1`**. A
force-space image is **ZVCF generalized-force representation**. None of these
may use bare **ZVCF** for the static baseline slice. ZVCF is an instantaneous
acceleration, not a state, generalized torque, or releasable trajectory.

## Decision 5: One DCR Expansion and One Comparable Space

**DECISION:** DCR expands to **Drift-Control Ratio**. Its numerator and
denominator must occupy the same acceleration or task-projected space, under a
declared metric and admissible control set. The denominator is bounded control
authority, not an unlabeled realized input.

**Rejected:** Full-state norms that mix coordinate and velocity units;
unweighted cross-space torque/acceleration ratios; and “Drift-to-Control Ratio”
as a competing expansion.

**Acronym collision:** DgCR remains **Drag-Curve Ratio** for the restitution-derived
$(1-\mathrm{COR})/(1+\mathrm{COR})$ ratio (distinct from aerodynamic drag).

## Decision 6: Symbol Convention

**DECISION:** Use $f(x)$ for drift, uppercase $G(x)$ for the input map,
lowercase $g(q)$ for gravity generalized force, and $u$ for the declared control
input.

**Reasoning:** This matches a common control-affine convention while preventing
one letter from denoting both gravity and input inside a document.

## Enforcement Decision

The terminology gate must:

1. parse canonical entries from `NOTATION.md`;
2. reject unknown explicit expansions, not merely listed known mistakes;
3. require a construction qualifier on first ZTCF use;
4. enforce ZVCF, DCR, and DgCR positive forms;
5. reject ZVCF defined as $-M^{-1}h(q,0)$ and ZTCF summed with
   $M^{-1}(\tau-g)$ or $M^{-1}(\tau-b(q,0))$ at a fixed state; and
6. fail closed when any enforced acronym lacks an authority entry.

Historical quotations may remain only through the existing explicit baseline.

## Cross-Repository Conformance

AffineDrift owns the public semantic authority. UpstreamDrift owns executable
model contracts. Its conforming profile must preserve these meanings while
adding implementation-specific details such as coordinates, units, contact
mode, tolerances, and provenance. An implementation profile may narrow a model
inventory, but may not redefine the object.

## Falsification and Reporting Boundary

Every numerical counterfactual report must state the construction, zeroed
channel, retained plant terms, initial or achieved state, coordinate/frame
convention, and horizon. Any DCR report must additionally state $W$,
$\mathcal U(x)$, $\varepsilon$, and sensitivity to those choices. None of these
mechanical quantities alone establishes muscle recruitment or a universal golf
strategy.
