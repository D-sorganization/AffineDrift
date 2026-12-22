# AD-B-03: Give Every Embedded Figure a Committed Generator or an Honest Exemption

| Field                    | Value                                                                                               |
| ------------------------ | --------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-B-03`                                                                                           |
| Severity                 | Medium                                                                                              |
| Category                 | validation-gap                                                                                      |
| Auditor Confidence       | Confirmed-Reproduced                                                                                |
| Independent Verification | Not independently re-verified                                                                       |
| Domain                   | [AD-B](../domains/AD-B.md) — Mathematical Tool Modules, Figure Generators, Notebooks and Benchmarks |
| Suggested Issue Template | Bug report                                                                                          |
| Suggested Labels         | `bug`                                                                                               |
| Size                     | L                                                                                                   |
| Suggested Assignee       | Senior agent or interactive session                                                                 |
| Wave                     | 2                                                                                                   |
| Depends On               | None                                                                                                |
| Related                  | `AD-B-02`                                                                                           |
| Shares Files With        | `AD-F-01`, `AD-F-05`, `AD-G-07`, `AD-I-01`, `AD-J-10`                                               |
| Owner Decision Needed    | No                                                                                                  |
| Prior Coverage           | Not covered. F-AD-001 addressed four named figures only.                                            |
| Baseline Commit          | `d3e1c0dd8822`                                                                                      |

## Locations

- `articles/The_Geometry_of_Motion/figures/curve_stability_comparison.png`
- `articles/The_Geometry_of_Motion/figures/funnel_invariance_examples.png`
- `articles/The_Geometry_of_Motion/figures/learning_convergence_limits.png`
- `articles/The_Geometry_of_Motion/figures/motion_path_timing.png`
- `articles/The_Geometry_of_Motion/figures/orbital_transient_bounds.png`
- `articles/The_Geometry_of_Motion/figures/phase_coordination_limits.png`
- `articles/The_Geometry_of_Motion/figures/recursive_tree.svg`
- `articles/The_Geometry_of_Motion/figures/state_space_architecture.svg`
- `articles/The_Geometry_of_Motion/figures/stochastic_effort_examples.png`
- `articles/The_Geometry_of_Motion/figures/trajectory_objective_comparison.png`
- `articles/The_Physics_of_Golf/figures/aerodynamic_counterfactual.png`
- `articles/The_Physics_of_Golf/figures/brain_control_loop.svg`
- `articles/The_Physics_of_Golf/figures/gear_effect_impact.svg`
- `articles/The_Physics_of_Golf/figures/putting_break_capture.svg`
- `articles/The_Physics_of_Golf/figures/swing_launch_optimum.svg`
- `articles/The_Physics_of_Golf/quarto/ch19_aerodynamic_drag.qmd` (lines 332)
- `articles/The_Physics_of_Golf/quarto/ch31_swing_plane_launch.qmd` (lines 667)
- `articles/figures/impact_flight_operating_path.png`
- `articles/figures/modal_pendulum_acceleration_components.png`
- `articles/impact-mechanics-and-ball-flight.qmd` (lines 708)
- `articles/theory-part4.qmd` (lines 338)
- `evidence/projections/figure_exemptions.json`
- `src/tools/modal_pendulum_foreshortening.py`

## Problem

Forty-one figures embedded in published pages have no script, notebook or source file that names them. The exemption registry describes them as "generated in this repository from analytic models", which cannot be checked. Several are quantitative plots whose alt text states computed values.

## Evidence

`../evidence/AD-B/orphan_figs2.py.txt` output (embedded figures whose file stem appears in no source file outside `tests/`):

```
articles/figures: embedded=3 no-generator=2 -> ['impact_flight_operating_path.png', 'modal_pendulum_acceleration_components.png']
articles/The_Physics_of_Golf/figures: embedded=35 no-generator=13 -> ['aerodynamic_counterfactual.png', … 'gear_effect_impact.svg', … 'putting_break_capture.svg', … 'swing_launch_optimum.svg', …]
articles/The_Geometry_of_Motion/figures: embedded=26 no-generator=24 -> [… 'curve_stability_comparison.png', … 'funnel_invariance_examples.png', … 'learning_convergence_limits.png', … 'orbital_transient_bounds.png', … 'stochastic_effort_examples.png', 'trajectory_objective_comparison.png']
articles/tangent-hyperplanes-series/figures: embedded=2 no-generator=2 -> ['moving_tangent.svg', 'tangent_plane.svg']
```

Example alt text with numbers and no generator: "Angular speed reaches 2.24 radians per second without drag and 1.76 with drag. Mechanical energy stays at 5 joules without drag" (`ch19_aerodynamic_drag.qmd:332`); "Contours of carry loss form tilted ellipses around 14 degrees and 2400 RPM … conditional maximum at 14.5 degrees" (`ch31_swing_plane_launch.qmd:667`). Refutation attempt: for the one figure whose model is in this slice, `modal_pendulum_acceleration_components.png`, I recomputed the six values in its alt text from `modal_pendulum_foreshortening.py` and they match, so the figures are not shown to be wrong; they are unreproducible.

## Why It Is Wrong

The repository's own rule after F-AD-001 is that a figure presented as model output must be regenerable from a pinned computation. For these files there is nothing to regenerate from, so neither a reviewer nor CI can tell a computed curve from a drawn one, and a model correction (TH-01 changed the modal-pendulum coefficients) cannot propagate to the picture.

## Impact

Any of the 41 can silently disagree with the text or the code. Sixteen technical-review builders already exist for sibling figures in the same directories, so the gap is uneven: some figures in a chapter are reproducible and their neighbours are not.

## Fix Specification

1. Commit `../evidence/AD-B/orphan_figs2.py.txt` (adapted) as `scripts/check_figure_generators.py`: for every image embedded by a `.qmd`, require either a source file that names it or an entry in a new `data/figure_generator_exemptions.json` with a `kind` of `diagram` (no data), `external` (with source URL and licence) or `legacy-unreproduced`.
2. Classify the 41 files. Pure diagrams (`brain_control_loop.svg`, `recursive_tree.svg`, `state_space_architecture.svg` and similar) get `kind: diagram`.
3. For each quantitative plot (at least `aerodynamic_counterfactual.png`, `impact_flight_operating_path.png`, `modal_pendulum_acceleration_components.png`, `swing_launch_optimum.svg`, `gear_effect_impact.svg`, `putting_break_capture.svg`, `curve_stability_comparison.png`, `funnel_invariance_examples.png`, `learning_convergence_limits.png`, `orbital_transient_bounds.png`, `phase_coordination_limits.png`, `stochastic_effort_examples.png`, `trajectory_objective_comparison.png`, `motion_path_timing.png`) write a builder next to the existing ones in `docs/development/technical-review/` (or `scripts/`) that computes the plotted arrays from the equations and parameters in the embedding chapter, then regenerate the image.
4. Where a builder's output disagrees with the alt text, correct the alt text from the computed values.
5. Change the wording of the affected `figure_exemptions.json` reasons from "generated in this repository from analytic models" to the classification from step 2 until a builder exists.
6. Wire the new check into the fan-in quality gate.

## Tests to Add

- `tests/test_figure_generators.py`: runs the check; asserts zero unclassified embedded images.
- For each new builder, one test asserting two or three numbers quoted in the alt text against the builder's arrays (as `tests/test_pog_worked_examples_5599.py` does for worked examples).

## Acceptance Criteria

- [ ] Every embedded image is either named by a committed generator or carries an explicit non-"generated" exemption kind.
- [ ] No exemption says "generated … from analytic models" without a generator path.
- [ ] Each quantitative figure listed in step 3 regenerates from its builder.

## Size and Dependencies

L (many small builders; can be split per directory). Benefits from the canonical SVG comparison in AD-B-02.

## Reproduction Scripts

- [`orphan_figs2.py.txt`](../evidence/AD-B/orphan_figs2.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
