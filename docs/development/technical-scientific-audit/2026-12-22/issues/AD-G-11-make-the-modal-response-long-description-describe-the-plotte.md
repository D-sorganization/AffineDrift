# AD-G-11: Make the Modal-Response Long Description Describe the Plotted Three-Joint Data

| Field                    | Value                                                                                                                        |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-G-11`                                                                                                                    |
| Severity                 | Low                                                                                                                          |
| Category                 | docs-vs-code                                                                                                                 |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                         |
| Independent Verification | Not independently re-verified                                                                                                |
| Domain                   | [AD-G](../domains/AD-G.md) — Core Theory Articles: Affine Decomposition, Drift/Control, ZTCF/ZVCF, Superposition, Null Space |
| Suggested Issue Template | Bug report                                                                                                                   |
| Suggested Labels         | `bug`                                                                                                                        |
| Size                     | S                                                                                                                            |
| Suggested Assignee       | Low-level agent                                                                                                              |
| Wave                     | 3                                                                                                                            |
| Depends On               | None                                                                                                                         |
| Related                  | `AD-G-06`                                                                                                                    |
| Shares Files With        | `AD-G-03`, `AD-G-06`                                                                                                         |
| Owner Decision Needed    | No                                                                                                                           |
| Prior Coverage           | overlaps F-AD-001 (figure now computed; description not updated)                                                             |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                               |

## Locations

- `articles/superposition.qmd` (lines 1020-1025, 1024)
- `scripts/core_theory_figures/superposition.py` (lines 85)

## Problem

The figure is a 3 × 3 bar chart of `100 N·m × M(q)⁻¹` for the three-joint GolfModel. Its long description narrates a two-joint proximal/distal chart under "unit actuator torques", gives no values, and says distal torque exerts "an opposing reaction on the proximal segment", while the plotted response of the most proximal joint to distal torque is positive. The legend says "Unit torque at q_i" although the bars are per 100 N·m.

## Evidence

`articles/superposition.qmd:1024`: "The cross-channel coupling chart details the induced accelerations across joints under individual unit actuator torques. Applying torque solely at the proximal joint produces a direct positive acceleration on the proximal link along with an induced reaction acceleration on the distal link through the off-diagonal mass matrix term $M_{12}^{-1}$. Conversely, distal torque accelerates the clubhead while exerting an opposing reaction on the proximal segment."

`scripts/core_theory_figures/superposition.py:85`: `label=rf"Unit torque at $q_{index + 1}$",` with (`:91`) `axis.set_ylabel(r"$\Delta \ddot q_j$ (rad/s$^2$ per 100 N·m)")`.

Reproduction (`../evidence/AD-G/check_examples.py.txt`, `100·inv(SEGMENTS.rigid_mass_matrix(q))` at the pinned fixture `q = (0.2, −0.4, 0.6)`):

```text
[[ 145.06 -283.34  134.76]
 [-283.34  908.55 -752.21]
 [ 134.76 -752.21 1078.82]]
```

## Why It Is Wrong

Torque at joint 3 gives `(+134.76, −752.21, +1078.82)` rad/s²: the adjacent joint opposes, the proximal joint does not. The bars are relative joint accelerations, not clubhead acceleration. `$M_{12}^{-1}$` reads as the reciprocal of an entry; the quantity is `(M⁻¹)₁₂`.

## Impact

The text alternative — the only access a screen-reader user has to the figure — describes a different chart. No numeric consequence.

## Fix Specification

1. Replace the long description with: "Nine bars show $100\ \mathrm{N\,m}\times M(q)^{-1}$ for the rigid three-joint GolfModel at $q=(0.2,-0.4,0.6)$ rad. Columns of the matrix are the joint-acceleration responses to 100 N·m at one joint. Torque at joint 1 gives $(145.1,-283.3,134.8)$ rad/s²; at joint 2, $(-283.3,908.6,-752.2)$; at joint 3, $(134.8,-752.2,1078.8)$. Each torque accelerates its own joint positively and the adjacent joint negatively; joints 1 and 3 respond to each other with the same sign. These are relative joint accelerations through $(M^{-1})_{ij}$, not clubhead accelerations, and they add across inputs at this fixed state."
2. In `superposition.py:85` change the label to `rf"100 N·m at $q_{index + 1}$"`; regenerate the SVG with `python3 scripts/build_core_theory_figures.py`.

## Tests to Add

- `tests/test_core_theory_figures.py::test_modal_response_description_matches_bars` — compute `superposition_modal_responses().responses`, round to one decimal, and assert each of the nine values appears in the long-description text of `superposition.qmd`.

## Acceptance Criteria

- [ ] Long description states the model, state, units and the nine values.
- [ ] Legend and axis use the same torque basis.

## Size and Dependencies

S. Same regeneration run as AD-G-06.

## Reproduction Scripts

- [`check_examples.py.txt`](../evidence/AD-G/check_examples.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
