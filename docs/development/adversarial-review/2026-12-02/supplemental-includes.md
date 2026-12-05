# Landing Page and Shared Technical Includes

## MI-01: A Listed Falsifier Does Not Refute the Registered Metric-Dependence Claim

**Severity:** Medium. **Confidence:** High; independently cross-reviewed by the evidence reviewer.

**Sources:** `data/trust/claim_registry.json:220`, technical statement at lines 243–245;
generated public projection `_includes/generated/claims-ledger.qmd:45–50`, reached
through `evidence/claims.qmd`. The source registry is authoritative; do not repair
the generated include alone.

The bounded claim supplies an analytical example where changing a metric changes
DCR values or orderings. Its first falsifier instead asks for **an admissible state
family** where every positive-definite weighting gives the same scalar ordering.
An invariant family can coexist with a sensitive family. Its existence does not
invalidate the declared example or the statement that metric dependence can occur.

For a scalar control-affine system with drift acceleration `d`, input acceleration
`u`, and `|u| <= 1`, an induced norm with any positive scalar metric `w` gives
`DCR = sqrt(w)*|d| / sqrt(w) = |d|`. Drift values 2 and 3 retain their ordering for
every such metric. This satisfies the written falsifier while leaving multivariate
metric sensitivity intact. With a fixed nonzero denominator regularizer and common
unit capacity, the common positive factor likewise preserves ordering.

Conversely, for two-dimensional unit-ball inputs and drift vectors `e1` and `e2`
at two states, `W=diag(4,1)` gives ratios `[1,.5]`, whereas `W=diag(1,4)` gives
`[.5,1]`. These sensitive and invariant examples are logically compatible.

Executed independent reproduction:

```python
import numpy as np
for w in [.01, 1., 100.]:
    print(np.sqrt(w) * np.array([2., 3.]) / np.sqrt(w))
# [2., 3.] for each metric
for W in [np.diag([4., 1.]), np.diag([1., 4.])]:
    print(np.sqrt(np.diag(W)) / np.sqrt(np.linalg.eigvalsh(W).max()))
# [1., .5], [.5, 1.]
```

**Correction:** Define a failure to reproduce the specific declared reversal under
the same equations, states, metrics, input set and tolerances as a test of that
example. Do not use the existence of a different invariant family as its refutation.
Audit other registry falsifiers for the same existential/universal mismatch.
Finite tested input pairs or a narrow stable parameter range do not generally
refute an assertion that nonlinearity or sensitivity **can** occur. This finding
does not challenge the valid examples of metric dependence, promote a claim's
review status, or establish an empirical DCR threshold.

## Coverage and Positive Checks

Read root `index.qmd` completely, together with the substantive nongenerated shared
includes: `control-affine-attribution-boundary`,
`induced-acceleration-attribution-contract`, `mechanics-counterfactual-algorithm`,
`mechanics-force-taxonomy`, `mechanics-inverse-dynamics`,
`mechanics-wrench-inference`, `mechanics-zero-velocity`, both neural-timing boundary
includes and the Binder link. Equations for fixed-state load decomposition, wrench
reference shifts, virtual power and whole-system mechanical energy were challenged
algebraically. Their stated smooth-mode, reference-point, identifiability and
external-load accounting qualifications are appropriate; no additional governing
equation defect was established.

The mechanics algorithm's zero-velocity/gravity-off prose also occurs in TH-04's
incomplete retained-elastic-load intervention class. It is an additional locus,
not a new independent defect. Root introductory uses of passive drift are bounded
by declared model/input notes; they are not evidence of muscle identification.

Inspected generated claim-ledger technical statements/falsifiers, scientific-status
definitions, release/readiness summaries and explainer captions/transcripts. The
pendulum graphic's marked acceleration `-9.81*sin(-1.94)` is approximately 9.16;
adding the stated unit-inertia 5 N m input gives 14.16 rad/s² as displayed.
Generated persona and evidence-presentation tables received metadata/prose
screening, not independent qualification of every external software workflow.
Some combined output was truncated; it is not counted as complete visual/SVG or
table-cell verification. Existing generation/hash checks establish correspondence
to declared inputs, not scientific truth.

No full service-worker/browser, SVG geometry, video-frame, linked Binder execution,
live deployment, primary-paper or historical-PDF validation was performed in this
pass. Other report lanes cover software catalogs, trust hashes and interactive
rotation/impact mathematics.
