# Supplemental Technology and Reference Review

## Scope and Method

Reviewed source on 2026-12-02. This is a source-content audit, not confirmation of the live website, vendor specifications, current equipment rules, hardware operation, or product performance. Historical UpstreamDrift code was inspected at the revision cited by the article where indicated. Findings below distinguish directly demonstrated contradictions from an external-rule follow-up that remains unverified against a current primary source.

Severity uses the main report's P1–P3 convention. No published article, registry or application code was changed in this lane.

## Confirmed Findings

### ST-01 — The Normative Z-Up Delivery Table Sends Horizontal Azimuth Toward the Vertical Axis

**Severity:** P2. **Confidence:** high. **Location:** `NOTATION.md:434–475`, especially line 469, rendered through `pages/notation.qmd:25`.

The surrounding text explicitly defines the site default as `+X` downrange, `+Y` left and `+Z` up. The delivery table is expressly headed “Golf delivery angles (site default Z-up target frame).” Its club-path row uses `+Y` left, but the next row assigns launch azimuth/face horizontal to “+Z (golfer's right) when stated right positive.” In this declared frame, right is `-Y`, while `+Z` is vertical. The “when stated right positive” phrase selects a sign convention; it does not change which axis is horizontal. The following paragraph tells readers to map Y-up variants **to this table**, so it does not resolve the contradiction as an explicit Y-up exception.

**Counterexample:** At nonzero downrange velocity, adding a small `+Z` velocity changes elevation with no horizontal azimuth change. Adding `-Y` changes right-positive azimuth with no elevation change. A reader following the table cannot perform the correct conversion.

**Correction:** Replace the right-positive entry by `-Y` for this Z-up table, or explicitly label a separate Y-up table and supply the transformation. Add an azimuth/elevation unit-vector check, because descriptive “right” labels alone failed to catch the stale axis.

### ST-02 — Gear-Effect Scale Factors Have the Wrong Dimensions in the Implementation Inventory

**Severity:** P2. **Confidence:** high. **Location:** `articles/upstreamdrift-physics-models.qmd:183–190`.

The page writes spin as dimensionless gear factor times offset times speed times `350 rad s^-1` (or `150 rad s^-1`). With offset in metres and speed in metres/second, the right side has units `rad m²/s²`, not angular velocity. A heuristic still needs a dimensionally specified coefficient.

**Direct pinned evidence:** At `4a1c5f43433c8bbfbe48e269fb0fcfeb61266829`, `src/shared/python/physics/impact_model/utils.py:60–70` explicitly documents impact offset in metres, club speed in m/s, and `h_scale` and `v_scale` in **rad/m²**. Lines 82–85 multiply those quantities and correctly label the output rad/s. The article's formula does not faithfully carry those coefficient units even though its authority box says its equations quote that source.

**Correction:** Define `h_scale=350 rad/m²` and `v_scale=150 rad/m²`, then write `omega=gear_factor*offset*speed*scale`. Alternatively state explicitly that the numerical inputs have been normalized by 1 m and 1 m/s before writing a rad/s output coefficient. Preserve the existing uncalibrated-heuristic caveat; dimensional repair does not validate its physical coefficient.

### ST-03 — An Explicit Falsification Threshold Compares Force With an Unscaled Wrench Magnitude

**Severity:** P2. **Confidence:** high. **Location:** `pages/validation-roadmap.qmd:95–106`, particularly the Grip Wrench Nullspace row at line 102.

The threshold is “Internal grip force pair > 15% of resultant wrench magnitude.” A force has units N. A wrench contains force and moment components with units N and N m. A raw Euclidean magnitude of that six-vector is not a force and changes numerically when moment units change. The row does not define a characteristic length, weighting, selected force block, reference point, or denominator-zero policy. The preceding bilateral-hand row instead uses resultant **force**, which is a different and dimensionally meaningful comparison.

**Reproduction by units:** A resultant with 100 N and 10 N m has naive magnitude `sqrt(100²+10²)=100.50`; reporting the same moment as 10,000 N mm gives `sqrt(100²+10000²)=10000.50`. This changes an alleged 15% threshold by about a factor of 100 without changing the load. Comparing an internal force in N with either mixed vector has no invariant meaning.

**Correction:** Compare force with a specified resultant-force norm, or normalize wrench moments by a declared physical length and specify an appropriate metric. Name the common reference point and frame. Declare behavior for near-zero resultant force: a pure squeeze can have zero resultant yet nonzero internal force. Thresholds are planned scientific tests; they need computable definitions before execution.

The nearby passive-leakage row also names a dimensional generalized-velocity norm and a percentage without a normalization denominator. This deserves clarification rather than silently interpreting it as an implemented acceptance test.

### ST-04 — The Stimpmeter Equation Contains an Unmatched Closing Brace

**Severity:** P3. **Confidence:** high for source syntax; rendered behavior not tested. **Location:** `articles/upstreamdrift-physics-models.qmd:105–108`.

The expression begins `v = \\sqrt{\\frac{...}{...}}}` with one closing brace too many after the square-root fraction. The intended expression is `sqrt((2gh)/(1+(2/5)(R/r_eff)^2))`. TeX/MathJax handling can yield an error display or an unexpected literal. This report does not claim to have observed a rendered failure.

**Correction:** Remove the extra brace and render this page with the repository's configured math engine. Keep the numeric coefficient chain and distinct measured release-speed caveat intact.

### ST-05 — The Canonical CG-Offset Definition Confuses Face-Normal Depth With Heel Direction

**Severity:** P2. **Confidence:** high. **Locations:** `data/canonical_parameters.json:509–518`, rendered/generated as `PARAMETERS.md:25` and included by `pages/parameters.qmd`.

The parameter is a scalar position along the **face normal**, but its negative direction is described as “toward the hosel/heel.” Face-normal depth and heel-toe displacement are independent directions for an ordinary clubhead. The registry gives no geometry that would identify the face normal with the heel direction. A general vector from face center to the CG can have both components and cannot be encoded by that one scalar.

**Counterexample:** Set face center at the origin with outward unit normal `n=e_x` and heel direction `-e_y`. CGs `(-0.03,0,0)` m and `(-0.03,-0.02,0)` m have the same depth `n·r=-0.03` m but different heel offsets and impact moment arms. Calling negative depth “heel” obscures this mechanically material distinction.

**Correction:** Define a signed projection `d_CG=n·(r_CG-r_face)` and its inward/outward sign. Give a separate heel-toe component or complete vector for gear-effect and inertia calculations. Repair the JSON source and regenerate PARAMETERS.md rather than editing the generated table alone.

### ST-06 — Scope Summary Needs a More Precise Weighting Qualification

**Severity:** P3. **Confidence:** high for summary imprecision; the detailed normative discussion is correct. **Location:** `pages/scope-and-limits.qmd:38`.

The mathematical-consistency bullet says raw acceleration blocks remain chart-dependent “unless weighted or written covariantly.” Ordinary inertia weighting alone does not remove the Hessian term in an acceleration-coordinate transformation. The more detailed `NOTATION.md` DCR section explicitly says a kinetic-energy norm does not make drift coordinate invariant, so the scope summary is materially broader than its own normative reference.

**Counterexample:** In `q>0`, use a free scalar mechanical system `qddot=u`, with `q=1`, `qdot=1`, unit mass and bounded torque. Its zero-input coordinate acceleration is zero. Under `z=q²`, zero-input coordinate acceleration is 2 and the transformed inertia is `M_z=1/(4q²)=1/4`. The inertia-weighted drift magnitude is therefore `sqrt((1/4)*2²)=1`, while it is zero in q. Weighting did not restore invariance. A chosen connection/covariant acceleration or restriction to suitable transformations changes the claim.

The word “unless” need not logically assert that every weighting is sufficient; this is a misleading compressed qualification, not a demonstrated theorem or implementation failure. Independent cross-review therefore treats this as low-severity clarification.

**Correction:** Say that metrics must be transported for vectorial input increments, while raw drift acceleration remains chart-dependent under nonlinear configuration changes unless the acceleration definition is changed appropriately. Link the existing detailed counterexample instead of promising blanket weighted invariance.

## External-Rule Follow-Up Requiring Current Primary-Source Verification

### ST-Q1 — Universal 46-Inch “Regulation Maximum” Needs Its Local-Rule Scope

**Provisional severity:** P2. **Confidence:** high that the familiar general-equipment versus optional-local-rule distinction must be checked; **current December 2026 rule text was not verified**.

`data/canonical_parameters.json:301–310` and `PARAMETERS.md:16` call 46 inches (1.1684 m) the maximum allowed driver length under “USGA Rule 1-1c.” The known equipment-rule distinction is a general 48-inch maximum for clubs other than putters versus an optional 46-inch restriction under Model Local Rule G-10 for competitions adopting it. A software constant named `DRIVER_LENGTH_MAX_M` is not independent rule authority. A parameter intended for a particular tournament regime must name that regime.

A fresh HTTPS retrieval of the USGA equipment-rule page was attempted in this environment and blocked by the network proxy with HTTP 403. Consequently this review does not certify the current rule, its edition or tournament adoption. Resolve this candidate against the current USGA/R&A Equipment Rules Part 2 §1c and Model Local Rule G-10 before editing regulatory wording. Record their revision/effective dates and measurement method. If the distinction remains current, label both regimes separately; do not replace a properly scoped 46-inch competition default with an unqualified 48-inch value.

## Review Inventory and Depth

“Deep” means complete or essentially complete source reading of the technical explanation and its mathematical examples; it does not imply fresh external-source or hardware verification. “Screened” means metadata, headings, visible technical assertions or glossary entries were inspected without independently establishing every claim. Tool-output truncation boundaries are explicitly retained below.

| Source | Depth and Checks |
|---|---|
| `articles/markerless-mocap-camera-selection.qmd` (456 lines) | Deep technical reading: sampling, blur, throughput arithmetic, clock/exposure separation, stereo covariance and derivative noise; vendor capabilities and registry source support not independently re-fetched |
| `articles/technology-club-fitting.qmd` (496) | Deep complete reading: twist/wrench shifts, equipment interventions, beam/torsion units, radial preload, stiffness coupling, signed mesh integrals, proposed JSON and confidence/individual-interval distinctions |
| `articles/technology-force-measurement.qmd` (505) | Substantial technical reading: full wrench/COP derivations and sensor physics, pressure identifiability, force/energy boundary and bilateral partition; some literature-list and middle narrative portions were truncated in combined output, so complete source coverage is not claimed |
| `articles/technology-motion-capture.qmd` (312) | Deep complete reading: camera geometry, STA versus localization, orientation and observer distinctions, screw-axis conditioning, correlated uncertainty, IMU specificity and temporal sampling |
| `articles/launch-monitor-vendor-reference.qmd` (478) | Deep technical sections and broad vendor-catalog reading: point shifts, angles, closure, timing, error propagation and statistics; some combined output truncated catalog sentences, so individual vendor entries remain screened rather than newly independently verified |
| `articles/upstreamdrift-educational-integration.qmd` (203) | Deep complete reading: provider snapshot boundaries, engine algorithms, proposed versus executed learning exercises, DCR/DIR and contraction/Floquet caveats; did not run its provider workflow |
| `articles/upstreamdrift-learning-analytics.qmd` (146) | Read technical module inventory, MDP green-terminal example, scoring kernel, environment/randomization and import/imitation descriptions; code-backed catalogue screened, not all modules executed or pinned constants individually verified |
| `articles/upstreamdrift-physics-models.qmd` (259) | Deep complete source reading; direct pinned check of gear-effect coefficient units; remaining default/model catalogue screened rather than independently re-running all engines |
| `pages/notation.qmd` (38) | Read include wrapper and authority boundary; NOTATION.md content audited as described below |
| `NOTATION.md` | Deep reading of canonical drift/ZTCF/ZVCF/DCR definitions, symbol registry, rotations, twist/wrench, physical quantities, frame and delivery-sign sections; later overload/index/reference sections screened, not every symbol independently verified |
| `pages/parameters.qmd` (25), `PARAMETERS.md`, `data/canonical_parameters.json` | Read rendered table and authority wrapper; exact source registry rows inspected for findings; did not treat source-generation consistency as correctness evidence |
| `pages/glossary.qmd` (1447) | All technical-definition entries screened by extraction, with full late-alphabet entries additionally read. Ordinary mechanics definitions mostly appropriately qualified; motion-matching thresholds were not independently verified against their upstream runtime |
| `pages/validation-roadmap.qmd` (138) | Substantive technical review of stage/instrumentation description and full falsification matrix; found unscaled wrench threshold |
| `pages/scope-and-limits.qmd` (79) | Complete reading; found overbroad weighting statement |
| `pages/technology.qmd` (82), `pages/tools.qmd` (79) | Catalog/technical summary reading; no new independent proof is supplied by availability badges |
| `pages/ud-render-draft.qmd` (49), `pages/golfer-motion-viewer-draft.qmd` (42) | Draft/demo screening; synthetic/draft caveats inspected; browser/JS behavior not exercised |

The earlier `technical-pages.md` records deep review of `pages/Golf_Control_Theory.qmd`, `big-idea.qmd`, `tangent-hyperplanes.qmd`, `notation-quick-reference.qmd`, and all six UpstreamDrift reference/getting-started/headless pages. Its reported state-contract and reserve findings remain separate.

The remaining page sources were screened by metadata, headings and extracted technical/validation/capability assertions, not counted as substantive newly completed technical reviews:

- `pages/about.qmd`
- `pages/accessibility.qmd`
- `pages/book-reviews.qmd`
- `pages/collaborate.qmd`
- `pages/contact.qmd`
- `pages/content-inventory.qmd`
- `pages/contributor-guide.qmd`
- `pages/daydreams-doodles.qmd`
- `pages/development-roadmap.qmd`
- `pages/drifter-manifesto.qmd`
- `pages/how-to-read.qmd`
- `pages/overview.qmd` (also partly reviewed in the earlier report)
- `pages/privacy-policy.qmd`
- `pages/start-here.qmd`

Accessibility compliance, privacy/network behavior, current vendor specifications and deployment state require checks beyond this source-content screening. Some combined screening outputs were truncated; the table above deliberately does not convert those pages into complete line-by-line audits.

## Clean Checks and Limits

The camera article's 200 Hz/1 mm central-difference noise values (about 0.141 m/s and 98 m/s²), its independent 0.5-pixel stereo depth example (11.3 mm at 4 m), and its payload-rate arithmetic are consistent with the displayed formulas. The article explicitly distinguishes manufacturer modes from sustained rig performance and declares no physical commissioning.

The club-fitting article's bend/torsion equations have the appropriate force-density and moment-density units, retains off-diagonal beam stiffness, and does not mistake a watertight exterior for known mass distribution. Its synthetic data are expressly not integrated trajectories. The motion-capture article preserves observer versus coordinate distinctions and does not treat screw pitch as energy efficiency. No additional confirmed mathematical defect was established in those reviewed passages.

No new tests were added for these documentation findings. The supplemental mechanics report contains executed independent numerical checks for neighboring mechanics. This technology sweep used dimensional analysis, source comparison and algebra; it did not execute a physical camera/plate, launch-monitor benchmark, full import pipeline, live webpage or equipment-rule conformance test. External statistical and vendor assertions remain subject to primary-source replication by a reviewer with the necessary access.
