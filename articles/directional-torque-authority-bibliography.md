---
title: "Bibliographic Analysis: Directional Torque Authority"
description: "Companion bibliography for the AffineDrift Directional Torque Authority Stage-1 theory article: impedance and equilibrium-point control, impulse domain maps, and preregistration methodology."
---

## Bibliographic Analysis: Directional Torque Authority

### A) Concept Map

- **Impulse and Authority Mapping**

  - **Torque Pulse ($S_j$)**: Signed time integral of a declared net-joint torque channel ($\mathrm{N\,m\,s}$); the Stage-1 estimand.
  - **Moment-Arm Null**: Frozen first-order map from pulse to signed directional effect, the impulse-side reading of $\tau = J^\top F$.
  - **Operational-Space Coupling**: Inertia seen at the task axis; the weighted-norm form of the inverse index.

- **Motor Control Lineage**

  - **Mechanical Impedance**: Endpoint stiffness/damping/inertia programmed by co-contraction; why "net torque" is not "neural command".
  - **Equilibrium-Point / Referent Hypotheses**: Pulses as shifts of a referent, not forces on a frozen frame — a rival reading of the same $S_j$.
  - **Uncontrolled Manifold**: Directional variance structure; conceptual kin to the authority ellipsoid.

- **Preregistration Methodology**

  - **Preregistration**: Locking splits, tolerances, exclusions, and decision thresholds before data exist.
  - **Equivalence / Dead-Zone Testing**: Declaring an effect practically null requires a _pre-declared_ margin, not a failed significance test.
  - **Data Leakage**: Held-out grouping must not share a swing, session, or participant between fit and test sides.

### B) Bibliography (YAML)

This is a reading-candidate catalog, not a claim that every full text was
reviewed for this page. `related_ids` are editorial topic connections. Each
`scholar_link` is a constructed author-year search query; no DOI is claimed
here. The motor-control records below carry publisher- or Crossref-verified
titles, authors, and venues. The Directional Torque Authority track
claims no empirical result at Stage 1, so none of these works is cited as
evidence that humans produce the declared pulses.

```yaml
- id: hogan1984impedance
  title: "Adaptive control of mechanical impedance by coactivation of antagonist muscles"
  authors:
    - "Neville Hogan"
  year: 1984
  venue: "IEEE Transactions on Automatic Control"
  scholar_link: "https://scholar.google.com/scholar?q=Adaptive+control+of+mechanical+impedance+by+coactivation+of+antagonist+muscles+Hogan"
  clusters: ["motor-control", "impedance"]
  concepts: ["mechanical impedance", "co-contraction", "endpoint stiffness"]
  related_ids: ["gomi1996equilibrium"]
  references_out_ids: []

- id: uno1989trajectories
  title: "Formation and control of optimal trajectory in human multijoint arm movement: minimum torque-change model"
  authors:
    - "Yoji Uno"
    - "Mitsuo Kawato"
    - "Ryoji Suzuki"
  year: 1989
  venue: "Biological Cybernetics"
  scholar_link: "https://scholar.google.com/scholar?q=Formation+and+control+of+optimal+trajectory+in+human+multijoint+arm+movement+minimum+torque-change+model+Uno+Kawato+Suzuki"
  clusters: ["motor-control", "optimization"]
  concepts:
    ["trajectory formation", "minimum torque-change", "multi-joint control"]
  related_ids: ["gomi1996equilibrium"]
  references_out_ids: []

- id: gomi1996equilibrium
  title: "Equilibrium-point control hypothesis examined by measured arm stiffness during multijoint movement"
  authors:
    - "Hiroshi Gomi"
    - "Mitsuo Kawato"
  year: 1996
  venue: "Science"
  scholar_link: "https://scholar.google.com/scholar?q=Equilibrium-point+control+hypothesis+examined+by+measured+arm+stiffness+during+multijoint+movement+Gomi+Kawato"
  clusters: ["motor-control"]
  concepts: ["equilibrium point", "arm stiffness", "multi-joint arm"]
  related_ids: ["scholz1999ucm"]
  references_out_ids: []

- id: scholz1999ucm
  title: "The uncontrolled manifold concept: identifying control variables for a functional task"
  authors:
    - "John P. Scholz"
    - "Gregor Schöner"
  year: 1999
  venue: "Experimental Brain Research"
  scholar_link: "https://scholar.google.com/scholar?q=The+uncontrolled+manifold+concept+identifying+control+variables+for+a+functional+task+Scholz+Schoner"
  clusters: ["motor-control", "coordination"]
  concepts: ["uncontrolled manifold", "synergy", "goal-equivalent variance"]
  related_ids: ["gomi1996equilibrium"]
  references_out_ids: []

- id: nosek2015open
  title: "Promoting an open research culture"
  authors:
    - "Brian A. Nosek"
    - "Charles R. Ebersole"
    - "and colleagues"
  year: 2015
  venue: "Science"
  scholar_link: "https://scholar.google.com/scholar?q=Promoting+an+open+research+culture+Nosek+2015"
  clusters: ["metascience"]
  concepts: ["preregistration", "open science", "analysis plan"]
  related_ids: ["lakens2017equivalence", "kaufman2012leakage"]
  references_out_ids: []

- id: lakens2017equivalence
  title: "Equivalence tests: a practical primer for t tests, correlations, and meta-analyses"
  authors:
    - "Daniël Lakens"
  year: 2017
  venue: "Advances in Methods and Practices in Psychological Science"
  scholar_link: "https://scholar.google.com/scholar?q=Equivalence+tests+a+practical+primer+Lakens"
  clusters: ["metascience", "statistics"]
  concepts:
    ["equivalence margin", "null interpretation", "dead-zone thresholds"]
  related_ids: ["nosek2015open"]
  references_out_ids: []

- id: kaufman2012leakage
  title: "Leakage in data mining: formulation, detection, and avoidance"
  authors:
    - "Shachar Kaufman"
    - "Saharon Rosset"
    - "Cynthia Perlich"
  year: 2012
  venue: "ACM Transactions on Knowledge Discovery from Data"
  scholar_link: "https://scholar.google.com/scholar?q=Leakage+in+data+mining+formulation+detection+and+avoidance+Kaufman"
  clusters: ["metascience", "machine-learning"]
  concepts: ["data leakage", "grouped splits", "held-out design"]
  related_ids: ["nosek2015open"]
  references_out_ids: []
```

### C) Companion Bibliographies and Source Access

This catalog cross-links the sibling reading lists it builds on:

- [Force and Mobility Matrices Bibliography](force-mobility-matrices-bibliography.md) — the static duality $\tau = J^\top F$ behind the moment-arm null
- [Controllability Drift Ratio Bibliography](controllability-drift-ratio-bibliography.md) — controllability and normed input budgets the inverse index inherits
- [Affine Nature of the Golf Swing Bibliography](affine-nature-golf-swing-bibliography.md) — the consolidated framework these Stage-1 indices sit inside

No outgoing citation edge is asserted without checking the cited work's
reference list; `references_out_ids` is therefore empty throughout. The
Stage-1 mechanics themselves depend on nothing empirical: they are the
impulse identity and the pseudoinverse of a frozen linear map, both stated in
the article.
