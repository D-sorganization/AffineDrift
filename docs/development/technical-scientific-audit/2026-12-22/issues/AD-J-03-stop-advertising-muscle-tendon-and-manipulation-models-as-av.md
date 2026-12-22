# AD-J-03: Stop Advertising Muscle-Tendon and Manipulation Models as "Available" on the OpenSim and Drake Pages

| Field                    | Value                                                                                                                 |
| ------------------------ | --------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-J-03`                                                                                                             |
| Severity                 | Medium                                                                                                                |
| Category                 | docs-vs-code                                                                                                          |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                  |
| Independent Verification | Not independently re-verified                                                                                         |
| Domain                   | [AD-J](../domains/AD-J.md) — Technology Reviews, Model/Engine Pages, Companion Pages and Cross-Repository Consistency |
| Suggested Issue Template | Bug report                                                                                                            |
| Suggested Labels         | `bug`                                                                                                                 |
| Size                     | S                                                                                                                     |
| Suggested Assignee       | Low-level agent                                                                                                       |
| Wave                     | 2                                                                                                                     |
| Depends On               | None                                                                                                                  |
| Related                  | None                                                                                                                  |
| Shares Files With        | None                                                                                                                  |
| Owner Decision Needed    | No                                                                                                                    |
| Prior Coverage           | none                                                                                                                  |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                        |

## Locations

- `models/models-drake.qmd` (lines 60-69, 67-69)
- `models/models-opensim.qmd` (lines 3)
- `models/models-simulink.qmd`

## Problem

The OpenSim model page lists, under the heading "Available Models", full-body golf musculoskeletal models
"including detailed muscle-tendon units" and "Hill-type muscle models", and forward simulations "from muscle
activations". UpstreamDrift's OpenSim engine ships two torque-actuated models with **zero** muscles. The Drake page
likewise lists "Manipulation Models … including grasp planning" as available; the Drake engine contains no
grasp or manipulation model.

## Evidence

```text
models/models-opensim.qmd:62-84
<h2 class="category-title">Available Models</h2>
  <h3>Golf Swing Musculoskeletal Models</h3>
  <p>Full-body musculoskeletal models of the golf swing, including detailed muscle-tendon units,
  joint kinematics, and force analysis. These models enable analysis of muscle activation patterns, ...
  <h3>Forward Dynamics Simulations</h3>
  <p>Forward dynamics models that simulate movement from muscle activations and external forces, ...
  <h3>Muscle-Tendon Models</h3>
  <p>Detailed models of muscle-tendon units with Hill-type muscle models, enabling analysis of
  muscle force production, energy consumption, and coordination patterns in complex movements.</p>

models/models-drake.qmd:67-68
<h3>Manipulation Models</h3>
<p>Models for analyzing manipulation tasks, including grasp planning, contact modeling, ...
```

UpstreamDrift HEAD, `src/engines/physics_engines/opensim/models/` (command and output):

```text
$ for f in golf_humanoid.osim golf_humanoid_scaled.osim; do echo "$f: Millard=$(grep -c '<Millard2012EquilibriumMuscle' $f) \
  Thelen=$(grep -c '<Thelen2003Muscle' $f) DeGroote=$(grep -c '<DeGrooteFregly2016Muscle' $f) \
  CoordAct=$(grep -c '<CoordinateActuator ' $f) Coord=$(grep -c '<Coordinate ' $f) Body=$(grep -c '<Body ' $f)"; done
golf_humanoid.osim: Millard=0 Thelen=0 DeGroote=0 CoordAct=39 Coord=39 Body=23
golf_humanoid_scaled.osim: Millard=0 Thelen=0 DeGroote=0 CoordAct=39 Coord=39 Body=23
```

`src/engines/physics_engines/opensim/models/README.md:5, 24-26, 120-122`: "The model is the joint-torque-actuated
MVP body …", "… kinematics-focused descendant of the muscle-driven Rajagopal2016 model with the muscle force-set
already removed", "Muscles are **explicitly stripped for the MVP** … The post-MVP muscle path is tracked by issue
**#4134**". The `generated/` folder (`full_body_anthro_driver.osim`, `full_body_anthro_iron7.osim`) also contains no
`<…Muscle ` elements (count 0).

Drake: `grep -rli 'grasp' src/engines/physics_engines/drake` → 0 files; `grep -rli 'manipulation'` → 1 file
(`python/src/pose_editor_tab.py`, a pose-editor UI, not a model).

## Why It Is Wrong

"Available" on this site means "the linked item exists and you can inspect it" (`pages/tools.qmd` label legend;
`pages/how-to-read.qmd#publication-states`). No muscle-tendon golf model and no manipulation model exists in the
provider the page is describing. The page's own "Authority Boundary" box says it does not establish
"participant-calibrated muscle parameterization", which implies an uncalibrated muscle model exists; it does not.

Refutation attempt: checked whether muscles are provided through MyoSuite instead — they are, but on a separate
page and engine (`models/models-myosuite.qmd`, `myofullbody`), and the OpenSim page makes its own claim. Checked
`models/programming/engines.qmd`: it lists OpenSim as an experimental engine without any muscle capability claim.

## Impact

A biomechanics reader is told that muscle-activation and muscle-force analysis of the golf swing is available in
the OpenSim stack. The only thing the shipped models can produce is joint-torque inverse/forward dynamics. This is
the kind of statement a reviewer would treat as a capability claim.

## Fix Specification

1. `models/models-opensim.qmd`: change front-matter `description` (line 3) to
   "Torque-actuated skeletal models and inverse dynamics implemented in OpenSim for golf swing analysis; muscle models are not yet shipped."
2. Replace the "Available Models" block (lines 62-84) with two headed groups:
   - **"Shipped in UpstreamDrift"**: "Torque-Actuated Golf Humanoid" — "`golf_humanoid.osim` and
     `golf_humanoid_scaled.osim`: 23 bodies, 39 coordinates, 39 coordinate (joint-torque) actuators, no muscles;
     used for inverse kinematics and inverse dynamics." plus "Generated Full-Body Models With Club" —
     "`generated/full_body_anthro_driver.osim`, `generated/full_body_anthro_iron7.osim`".
   - **"Not Shipped (Planned)"**: move the three muscle items there, reworded: "Muscle-tendon (Hill-type) golf
     models and muscle-driven forward simulation are not part of the current OpenSim engine; the provider tracks
     the muscle path separately. For muscle-actuated models see the MyoSuite page."
     Keep all headings in title case.
3. In the "Authority Boundary" box, replace "individual participant-calibrated muscle parameterization" with
   "any muscle-level quantity (the shipped OpenSim models are torque-actuated)".
4. `models/models-drake.qmd:67-69`: remove the "Manipulation Models" item or move it under a "General Drake
   Capabilities (Not Shipped Here)" heading; keep only items that correspond to files under
   `src/engines/physics_engines/drake/` at the pinned provider commit.
5. Apply the same rule to `models/models-simulink.qmd` "Available Models" cards: each card must name the provider
   path it refers to, or move to "Not Shipped".
6. Do not edit `_site/`; these are hand-written `.qmd` HTML blocks. Ship a change fragment.

## Tests to Add

- `tests/test_model_pages_claims.py::test_opensim_page_does_not_claim_muscle_models_available` — parse
  `models/models-opensim.qmd`; assert that the element with id `available-models` contains none of
  `muscle-tendon`, `Hill-type`, `muscle activation` (case-insensitive) unless inside a block whose heading contains "Not Shipped".
- `tests/test_model_pages_claims.py::test_available_model_cards_name_a_provider_path` — for
  `models/models-{opensim,drake,simulink}.qmd`, every `<h3>` under `#available-models` is followed by a paragraph
  containing a backticked provider path.

## Acceptance Criteria

- [ ] No model page lists under "Available Models" an item that has no corresponding provider path.
- [ ] The OpenSim page states that the shipped models are torque-actuated and muscle-free.
- [ ] Both new tests pass; `python3 scripts/check_title_case.py` passes.

## Size and Dependencies

S (< 80 changed lines across three pages, plus ~60 lines of tests). Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
