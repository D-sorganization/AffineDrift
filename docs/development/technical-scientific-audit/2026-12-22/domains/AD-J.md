# AD-J: Technology Reviews, Model/Engine Pages, Companion Pages and Cross-Repository Consistency

Findings in this domain: 13 (9 Medium, 4 Low).

## Auditor Summary

_Written before independent verification. Where a count or severity here differs from the findings table, the table governs._

This slice is AffineDrift's outward-facing measurement-technology reviews (launch monitors, motion capture,
force plates, club fitting, camera selection, shot patterns) and its "what UpstreamDrift actually does"
layer: engine/model pages, pinned implementation inventories, the programming-companion consumer and the
roadmap pages. The physics and arithmetic in the technology articles are in good shape: every worked number
I recomputed (about 60 values) reproduces, the shot-pattern tables regenerate exactly from the committed
CSV, the engine-protocol runnable examples reproduce to the printed digits against UpstreamDrift HEAD, and
the companion consumer really does verify digests before parsing, as the pages say. ZTCF/ZVCF naming on the
engine-protocol page and in `NOTATION.md` agrees with UpstreamDrift `SPEC.md` §4. The risk is concentrated in
**staleness and cross-repository drift**: pages pinned to mid-November commits still describe as "current
main" behaviour that UpstreamDrift changed the next day (whole-body control), one inventory row is false even
at its own pin (impact model), hand-written model pages advertise "available" musculoskeletal and
manipulation models that UpstreamDrift does not ship, a corrected falsification threshold was fixed in prose
but not in the governed atlas data, and the pin-freshness tooling never compares a review date with today, so
two "Pinned (reviewed)" snapshots are three weeks overdue with no signal. No Critical or High findings;
7 Medium (AD-J-01 to AD-J-06 and AD-J-10) and 6 Low (AD-J-07, -08, -09, -11, -12, -13).

## Coverage Ledger

- **Read in full:**
  - `articles/technology-launch-monitors.qmd`, `articles/technology-motion-capture.qmd`,
    `articles/technology-club-fitting.qmd` (496 lines), `articles/markerless-mocap-camera-selection.qmd` (456),
    `articles/shot-pattern-analysis.qmd` plus `articles/shot_pattern_analysis/{data/*,source_manifest.json,generators/README.md}`
  - `articles/technology-force-measurement.qmd` lines 25–431; `articles/launch-monitor-vendor-reference.qmd` lines 30–440
  - `articles/upstreamdrift-physics-models.qmd`, `articles/upstreamdrift-humanoid-balance.qmd`,
    `articles/upstreamdrift-whole-body-control.qmd`, `articles/upstreamdrift-learning-analytics.qmd`
  - `pages/upstreamdrift-engine-protocol.qmd` (1–700), `pages/upstreamdrift-conventions.qmd`,
    `pages/upstreamdrift-getting-started.qmd`, `pages/upstreamdrift-headless-and-agents.qmd`,
    `pages/upstreamdrift-backend-traces.qmd`, `pages/development-roadmap.qmd`,
    `pages/overview.qmd` (60–162), `pages/validation-roadmap.qmd` (20–138)
  - `models/models-{mujoco,drake,pinocchio,opensim,myosuite,simulink,pendulum,myosim}.qmd` (prose),
    `models/golf-model-maps.qmd`, `models/golf-urdf-joint-map.qmd`, `models/programming/{index,engines}.qmd`,
    `models/programming/freshness.qmd` (1–80)
  - `src/affine_control/programming_companion/{__init__,errors,consumer,transport,policy,validation,store}.py`
  - `data/companion/{active-lock.json,acquisition.json,pins.json}`, `data/upstreamdrift/physics_models_contract.json`,
    `data/upstreamdrift_golf_models/manifest.json`, `data/trust/{ztcf,dcr,proximal_distal}_falsification_atlas.json` (threshold fields)
  - Prior review: `docs/development/adversarial-review/2026-12-02/` (README, `findings-index.csv`, technical-pages and supplemental reports)
- **Swept (search / structural read):**
  - `pages/upstreamdrift-capture-to-model-pipeline.qmd` lines 20–120 and 376–410 (CLI subcommands checked against UpstreamDrift)
  - `pages/{technology,tools,start-here,how-to-read}.qmd` (prose skim; status wording)
  - `resources/*.qmd` (grep for factual statements; read `on-ramp-paths.qmd` 54–58, 139–144, 311–317,
    `educator-resources.qmd` 531–540, `resources-software.qmd` SwingNet paragraph)
  - `models/models.qmd` 150–166, `models/_generated/golf-model-maps-mujoco.qmd` (provenance lines)
  - `articles/Launch_Monitor_Technology_Review/sections/*` (grep of numeric claims; `appendix-e-screw-kinematics.tex` 255–295 read)
  - `articles/bosch_integration/**` (1,560 lines; grep for numeric claims only)
  - `scripts/check_upstreamdrift_physics_models.py`, `scripts/check_companion_pins.py` (296–360),
    `scripts/generate_companion_freshness.py`, `scripts/verify_mocap_camera_registry.py` (date logic),
    `src/tools/utils/evidence_ladder.py`, `tests/test_ztcf_dcr_falsification_atlases.py`
- **Not examined (and why):**
  - `articles/upstreamdrift-educational-integration.qmd`, `pages/content-inventory.qmd`,
    `pages/upstreamdrift-capture-to-model-pipeline.qmd` lines 121–375 (time; bundle-adjustment residual algebra not re-derived)
  - `models/{hybrid-impact-contact,model-ladder}.qmd` and other non-engine model pages; bodies of
    `models/programming/{programs,features,workflows,provenance}.qmd` (generated; only record counts and anchors checked)
  - `src/affine_control/programming_companion/{catalog_generator,tools_catalog,catalog_counts,models}.py`;
    `schemas/**` other than the companion schema digest
  - `articles/technology-force-measurement.qmd` 432–505, `launch-monitor-vendor-reference.qmd` 440–478,
    the LaTeX manuscript sections other than Appendix E, the mathematics of the two `bosch_integration` chapters
  - Most `resources/*` pages (books, videos, datasets, research-review stubs); browser JavaScript everywhere (out of slice)
  - Vendor accuracy figures quoted from papers (Leach 2017, Shaw 2023, Bliss 2026, etc.) were **not** checked
    against the source papers; only internal consistency was checked. One abstract (Wood, Henrikson and Broadie 2018) was checked.
- **Executed checks** (scripts in `<audit-workdir>/AD-J/`):
  - `pend_probe.py` — engine-protocol pendulum example at UpstreamDrift HEAD: `a_drift [-4.66346321 4.19728339]`, `a_ctrl [0.07656478 1.94276722]` (page values reproduced)
  - `mj_probe.py` — MuJoCo example: free-chain `|c − M⁻¹τ|max = 3.55e-15`, closed-loop 64.7708, split residual 8.9e-16 (page: 3.6e-15, 64.77)
  - `lm_checks.py` — Doppler 71.5759 Hz/mph at 24 GHz, 31.3145 at 10.5 GHz; rotation-order 22.5005°; face-inference 1.28947° ± 0.19535°; `ω × r = (0, 1.2, 0.4)`
  - `companion_check.py` — snapshot manifest and schema SHA-256 equal `active-lock.json`; record counts 85/71/15/5
  - `pins_due.py` — pin states 23 review-required / 7 pinned / 1 active; two pinned entries past `review_due`
  - `mjcf_drift.py`, `mjcf_tables.py`, `mjcf_at_pin.py` (aborted: f-string symbol) — vendored MJCF vs upstream symbols; the four source modules at pin `625a16e6` are byte-identical to HEAD, so the HEAD comparison holds at the pin
  - `atlas_check.py`, `roadmap_vs_atlas.py` — atlas record counts and threshold text vs `pages/validation-roadmap.qmd`
  - `shot_table.py` — 24 scoring rows recomputed from `articles/shot_pattern_analysis/data/*`; ranges, Monte Carlo SEs and CI sign counts reproduced
  - `link_paths.py` — 118 distinct pinned UpstreamDrift `blob`/`tree` paths in slice pages; 0 missing at UpstreamDrift HEAD
  - `lmm01_check.py` — Appendix E closure-rate formula in the manuscript's y-up frame
  - `trace/trace_probe.py` — backend-traces single-trace and batch layout assertions pass at HEAD (HDF5 part not run: `h5py` absent)
  - `impact_probe.py` — UpstreamDrift `RigidBodyImpactModel` with a 20 mm offset changes club angular velocity (0 → 130 rad/s)
  - `ud-sim run` worked example from `pages/upstreamdrift-headless-and-agents.qmd`: CLI accepted the arguments and wrote `record.json`; the worker then failed with "runtime unavailable (… requires the vendor/ud-tools submodule…)" — environmental, success path not confirmed
  - Read-only `gh api` GETs: existence/date of eight pinned commits; file contents at pins `4a1c5f43`, `3afe09c1`, `c8814a1b`, `625a16e6`, `8cc236c6`; state of UpstreamDrift PR #15025 and issues #15010, #15011
  - `angle_zero.py` — atlas ratio `‖Δq‖_M/‖q‖_M` changes from 0.5 % to 6.8 % with the angle zero; velocity ratio unchanged (AD-J-04)
  - `mixed_repr.py` — JaxSim Inertial/Mixed/Body conversion checked numerically (AD-J-05)
  - Source of the published `jaxsim` 0.9.0 and 0.10.0 wheels read (downloaded to the work directory, not installed or run)
  - One web fetch of JaxSim's public source (`src/jaxsim/api/common.py` on `raw.githubusercontent.com`); `jaxsim.readthedocs.io` was not reachable
- **Completion note:** the audit was finished by a second auditor, who re-opened the cited lines for AD-J-04 to AD-J-13,
  re-ran `pins_due.py`, `roadmap_vs_atlas.py`, `lmm01_check.py` and `mjcf_tables.py`, and did not re-verify AD-J-01 to
  AD-J-03 or the Verified Correct list. No repository test suite run is recorded for this slice.
- **Environment caveats:** both repositories are shallow clones; `vendor/ud-tools` is not initialised (worked around
  with `PYTHONPATH=<checkouts>/Tools/src`); a few missing imports (`simpleeval`, `pydantic`, `pydantic-settings`,
  `defusedxml`) were installed with `pip --target` into my work directory only. Nothing under `<checkouts>/` was
  edited. Disclosure: my first two Python runs against UpstreamDrift did not set `PYTHONDONTWRITEBYTECODE=1` and may
  have written git-ignored `__pycache__/*.pyc` files under `<checkouts>/UpstreamDrift/src/` and `<checkouts>/Tools/src/`
  (those directories already existed); every later run set the variable.

## Verified Correct

- **Engine-protocol runnable examples** (`pages/upstreamdrift-engine-protocol.qmd:159-162, 208-220`) reproduce at
  UpstreamDrift HEAD to every printed digit (pendulum drift/control accelerations; MuJoCo `|c − M⁻¹τ|` 3.55e-15;
  closed-loop 64.77; `compute_control_acceleration_at_state` identical). The page's counterfactual-name table matches
  the HEAD interface (`src/shared/python/engine_core/_dynamics_interface.py`: `compute_drift_acceleration`,
  `compute_control_acceleration`, `compute_gravity_only_acceleration`, `compute_ztcf`, deprecated `compute_zvcf`).
- **ZTCF/ZVCF naming.** `NOTATION.md:47-134` (pointwise ZTCF = drift `ztcf/1`; canonical ZVCF = control increment
  `zvcf/2`; `zvbl/1` is the zero-velocity baseline; integrated trajectories are not additive) agrees with UpstreamDrift
  `SPEC.md:69-80`. The one residual legacy wording I found is in a learning-path answer (see AD-J-13).
- **Pinned links.** All 118 distinct UpstreamDrift paths linked from slice pages exist at UpstreamDrift HEAD; all
  eight pinned SHAs I queried exist upstream.
- **Programming companion.** `consumer.py`/`transport.py`/`validation.py`/`store.py` implement what
  `models/programming/index.qmd` claims: allow-listed exact-commit URLs, no redirects, bounded payload, SHA-256 check
  before JSON parsing, duplicate-key rejection, Draft 2020-12 validation, commit and schema-ID binding, canonical
  lock bytes, snapshot re-verification. The active snapshot's manifest and schema hash to exactly the digests in
  `data/companion/active-lock.json` and on `models/programming/freshness.qmd`; catalog counts 85/71/15/5 match;
  provider state "draft" with five blockers is reproduced verbatim.
- **Technology articles (manufactured numbers).** Launch monitors: Doppler shifts, groove/ISA examples, rank counts,
  rotation-order and face-inference examples. Motion capture: stereo depth error, lever-arm, screw, frame-travel and
  alias examples. Force measurement: COP example, droop 4.9 %/0.5 %, gain 1.042, 1300 → 700 Hz alias. Club fitting:
  twist, beam, tetrahedron, centrifugal 79.2 + 416 = 495.2 N, CI half-widths 1.6464 and 8.232. Camera selection:
  payload table (2.812, 3.023, 3.666, 2.069 Gbit/s), 11.3 mm depth σ, 3.846 m bias, σ_v = 0.141 m/s,
  σ_a = 98.0 m/s². Vendor reference: `v_Q = (2, 45, 0)`, 2.54°, screw-pitch ratio 0.447 rad/m, Bland–Altman and ICC
  statements. All recomputed by hand or in `lm_checks.py`; no discrepancy above rounding.
- **Camera-selection "as implemented" statements** match UpstreamDrift: `geometry._covariance` is `σ²·pinv(JᵀJ)`,
  `rig/sync.py` reports one frame interval of uncertainty. The page's description of the registry verifier
  ("review dates expired relative to the registry date") is accurate; no registry claim is past `review_due` today.
- **Shot-pattern analysis.** 24 scoring rows (16 available, 8 conditional-only) recomputed from committed data;
  ranges, Monte Carlo standard errors, CI sign counts and exclusion maxima reproduce `scoring_table.md`; σ_angle
  1.46°, σ_distance 0.057 and the three-putt logistic `5.49 − 0.106·ft + 0.000563·ft²` (−0.00398) match
  UpstreamDrift `src/tools/shot_pattern_analysis/scoring.py:173-174`.
- **Physics-models inventory constants** (all except the impact row in AD-J-02) match UpstreamDrift HEAD: hole
  radius 0.054, `_roll_g = 5.0 / 7.0`, Stimp release 1.83 m/s, sliding μ 0.40, spin decay 0.05 s⁻¹, COR 0.83,
  contact 0.0005 s, lift caps 0.26 (Rust) and 0.155, `cd0=0.21`, gear scales 350/150 with factor 0.5, injury bands.
  Capture-speed 1.637 m/s and critical grade 7.84 % recomputed.
- **Humanoid-balance page.** ZMP component equations and signs re-derived from the moment balance and match;
  ω = √(9.81/0.9) = 3.30 rad/s and ξ = 0.151 m check; code constants (1e-6 guard, 0.01 m floor, 0.13/0.075 m
  half-sizes, 50 kg fallback, 0.1 m contact spread) match UpstreamDrift HEAD.
- **Getting-started and headless pages** match UpstreamDrift HEAD README/`pyproject.toml` (commands, extras,
  `requires-python = ">=3.11,<3.13"`, `ud-sim`/`ud-sim-mcp`, MCP tool names, private-mode variables).
- **Model pages.** Golfer URDF structural claims (43 revolute + 4 fixed joints, Pinocchio `nq = nv = 43`, fixed
  chain to club head) hold at HEAD; MJCF DOF/joint/range/actuator tables are unaffected by the snapshot drift in
  AD-J-09 (joint names, ranges, axes and control ranges identical); support tiers (MuJoCo supported; Drake and
  Pinocchio extended; OpenSim and MyoSuite experimental) match; `myofullbody` `reserve_weight = 100` matches.
- **Backend-traces layout** assertions pass at HEAD for single and batch traces.

## Prior-Review Status

Prior review: `docs/development/adversarial-review/2026-12-02/`. Items outside this slice are marked.

| Prior ID                   | Title                                                                                | Status Now                                                                                                                                                             | Evidence                                                                                                |
| -------------------------- | ------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| TP-01                      | The Conventions Reference Gives Incompatible Floating-Base Contracts                 | Partly fixed — page now states `[v_world; ω_body]` and flags the JaxSim reversal, but the JaxSim "mixed" description is wrong (AD-J-05)                                | `pages/upstreamdrift-conventions.qmd:78`                                                                |
| TP-02                      | Reserve RMS Is an Optimization Residual, Not Proof of Muscle Infeasibility           | Fixed                                                                                                                                                                  | `pages/upstreamdrift-capture-to-model-pipeline.qmd:402-408`                                             |
| ST-02                      | Gear-Effect Scale Factors Have the Wrong Dimensions                                  | Fixed (`rad m⁻²`)                                                                                                                                                      | `articles/upstreamdrift-physics-models.qmd:183-190`                                                     |
| ST-03                      | An Explicit Falsification Threshold Compares Force With an Unscaled Wrench Magnitude | Partly fixed — prose corrected, governed atlas data unchanged (AD-J-04)                                                                                                | `pages/validation-roadmap.qmd:101-102`; `data/trust/ztcf_falsification_atlas.json:22,33`                |
| ST-04                      | The Stimpmeter Equation Contains an Unmatched Closing Brace                          | Fixed                                                                                                                                                                  | `articles/upstreamdrift-physics-models.qmd:106`                                                         |
| INT-01                     | Vendored MJCF Files Do Not Reproduce Their Declared Upstream Revision                | Still present (reproduced against the declared commit, AD-J-09)                                                                                                        | `data/upstreamdrift_golf_models/manifest.json`; `data/upstreamdrift_golf_models/mujoco/canonical.xml:2` |
| INT-02                     | A SHA-256 Digest Is Described as a Signature                                         | Fixed                                                                                                                                                                  | `models/programming/index.qmd:91-93`                                                                    |
| INT-03                     | The Tools Catalog's Claimed Program-Record Link Has No Source Anchor                 | Fixed (anchor now emitted)                                                                                                                                             | `models/programming/programs.qmd:87`                                                                    |
| CAT-01                     | The On-Ramp Teaches Readers to Infer Scientific Status From Software Maturity        | Still present (AD-J-13)                                                                                                                                                | `resources/on-ramp-paths.qmd:143-144`                                                                   |
| CAT-02                     | SwingNet Percentages Omit Their Metric and Evaluation Conditions                     | Still present (AD-J-13)                                                                                                                                                | `resources/resources-software.qmd:223`                                                                  |
| LMM01                      | Appendix E Mixes Z-Up Formulas Into Its Explicit Y-Up Delivery Frame                 | Still present — closure azimuth and low point still use the wrong axis (AD-J-10); the frame sentence and path/attack formulas were already correct at the prior review | `articles/Launch_Monitor_Technology_Review/sections/appendix-e-screw-kinematics.tex:278-290`            |
| (locus)                    | On-ramp answer describing ZVCF as a "velocity-reset" evaluation                      | Still present (AD-J-13)                                                                                                                                                | `resources/on-ramp-paths.qmd:57`                                                                        |
| (locus)                    | `models/models.qmd` "installed 2026-11-11" vs lock date                              | Still present (AD-J-13)                                                                                                                                                | `models/models.qmd:161`; `data/companion/acquisition.json:17`                                           |
| MOD-01                     | Equipment Contrast Measurement Variance Is Understated                               | Still present; **outside this slice** (reported for the owning slice)                                                                                                  | `src/affine_control/equipment_response_analysis.py:272`                                                 |
| ST-01, ST-05, ST-06, TP-03 | NOTATION / other-chapter items                                                       | Could not determine (outside this slice, not re-checked)                                                                                                               | —                                                                                                       |

## Findings

| ID                                                                                             | Severity | Category            | Confidence           | Size | Title                                                                                                 |
| ---------------------------------------------------------------------------------------------- | -------- | ------------------- | -------------------- | ---- | ----------------------------------------------------------------------------------------------------- |
| [`AD-J-01`](../issues/AD-J-01-re-pin-the-whole-body-control-reference-it-reports-a-fixed-c.md) | Medium   | docs-vs-code        | Confirmed-By-Reading | S    | Re-Pin the Whole-Body Control Reference; It Reports a Fixed Controller as Broken on "Current Main"    |
| [`AD-J-02`](../issues/AD-J-02-correct-the-impact-model-row-and-make-the-ci-re-verifies-thi.md) | Medium   | docs-vs-code        | Confirmed-Reproduced | S    | Correct the Impact-Model Row and Make the "CI Re-Verifies This Pin" Claim True                        |
| [`AD-J-03`](../issues/AD-J-03-stop-advertising-muscle-tendon-and-manipulation-models-as-av.md) | Medium   | docs-vs-code        | Confirmed-Reproduced | S    | Stop Advertising Muscle-Tendon and Manipulation Models as "Available" on the OpenSim and Drake Pages  |
| [`AD-J-04`](../issues/AD-J-04-bring-the-governed-falsification-atlases-into-line-with-the.md)  | Medium   | validation-gap      | Confirmed-Reproduced | S    | Bring the Governed Falsification Atlases Into Line With the Corrected Roadmap Thresholds              |
| [`AD-J-05`](../issues/AD-J-05-correct-the-jaxsim-base-velocity-row-on-the-conventions-page.md) | Medium   | scientific-accuracy | Confirmed-Reproduced | S    | Correct the JaxSim Base-Velocity Row on the Conventions Page                                          |
| [`AD-J-06`](../issues/AD-J-06-make-the-companion-pin-tooling-report-overdue-reviews.md)        | Medium   | validation-gap      | Confirmed-Reproduced | M    | Make the Companion Pin Tooling Report Overdue Reviews                                                 |
| [`AD-J-07`](../issues/AD-J-07-update-the-domain-randomization-and-imitation-defaults-on-th.md) | Low      | docs-vs-code        | Confirmed-By-Reading | S    | Update the Domain-Randomization and Imitation Defaults on the Learning-Analytics Page and in Volume 0 |
| [`AD-J-08`](../issues/AD-J-08-replace-the-superseded-python-bound-on-the-overview-page.md)     | Low      | docs-vs-code        | Confirmed-By-Reading | S    | Replace the Superseded Python Bound on the Overview Page                                              |
| [`AD-J-09`](../issues/AD-J-09-regenerate-the-vendored-mjcf-snapshots-from-the-commit-they.md)  | Medium   | validation-gap      | Confirmed-Reproduced | M    | Regenerate the Vendored MJCF Snapshots From the Commit They Claim                                     |
| [`AD-J-10`](../issues/AD-J-10-use-the-horizontal-axes-for-face-closure-and-low-point-in-ap.md) | Medium   | scientific-accuracy | Confirmed-Reproduced | S    | Use the Horizontal Axes for Face Closure and Low Point in Appendix E                                  |
| [`AD-J-11`](../issues/AD-J-11-remove-the-qualified-simulation-rung-from-source-reading-inv.md) | Low      | docs-vs-code        | Confirmed-By-Reading | S    | Remove the Qualified-Simulation Rung From Source-Reading Inventories                                  |
| [`AD-J-12`](../issues/AD-J-12-derive-the-roadmap-s-measurement-status-catalog-from-the-pro.md) | Low      | docs-vs-code        | Confirmed-Reproduced | S    | Derive the Roadmap's Measurement Status Catalog From the Protocol Library                             |
| [`AD-J-13`](../issues/AD-J-13-correct-five-small-statements-on-the-learning-software-model.md) | Medium   | docs-vs-code        | Confirmed-By-Reading | S    | Correct Five Small Statements on the Learning, Software, Model and Engine Pages                       |

## Open Questions

1. **UpstreamDrift whole-body controller.** Torques are clipped to `torque_limits` before the contact term is
   subtracted, so the returned `τ` can exceed the limits. Is that order intended? For the UpstreamDrift slice (see AD-J-01).
2. **UpstreamDrift JaxSim adapter.** The `MIXED` docstring in `velocity_conventions.py` contradicts JaxSim's source.
   The state adapter also appears to pass JaxSim's Inertial `base_linear_velocity` through without the `p×ω` term, which
   would be exact only when the base is at the world origin or not rotating. I read the code but did not run JaxSim.
   A live test with the base away from the origin would settle it.
3. **Published accuracy figures.** Vendor and independent accuracy numbers in the technology articles (Leach 2017,
   Shaw 2023, Bliss 2026 and others) were not compared with the papers.
4. **`ud-sim run` success path.** The worked example on the headless page parses and writes a record, but the run could
   not finish here because `vendor/ud-tools` is not initialised.
5. **Flight-model spread.** The physics page's figure of about 22 yd between flight models was not re-measured at HEAD.
6. **MOD-01** (`src/affine_control/equipment_response_analysis.py:272`) is still present but belongs to another slice.

---

`<audit-workdir>` was a temporary directory. Only the scripts and output that an issue cites were kept; they are in [evidence/AD-J](../evidence/AD-J/).
