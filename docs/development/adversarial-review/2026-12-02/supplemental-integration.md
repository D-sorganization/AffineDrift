# Supplemental Model-Map and Integration-Catalog Review

Review date: 2026-12-02. This pass examines generated model-map sources, provider freshness and provenance promises, programming catalogs, and repository catalogs. It separates source correspondence from execution and scientific correctness. No source or model files were corrected.

## Findings

### INT-01: Vendored MJCF Files Do Not Reproduce Their Declared Upstream Revision

**Severity: Medium. Confidence: High; independently compared pinned Git objects and local XML.**

**Source locations:** `models/golf-model-maps.qmd:8`, `models/_generated/golf-model-maps-mujoco.qmd:3`, `data/upstreamdrift_golf_models/manifest.json:4` through 36; `data/upstreamdrift_golf_models/mujoco/canonical.xml:2`, `advanced.xml:2` and 354–361, `full_body.xml:2` and 210–213, `upper_body.xml:2` and 151–152.

The page and generated table attribute the four model snapshots to UpstreamDrift commit `625a16e6897b88ab29fb5a64c65ecee820dd58f5`. The manifest supplies source-module paths and symbol names. However, rendering those source symbols using the constants at that exact commit produces different model parameters from the checked-in snapshots.

| Parameter | Vendored Snapshot | Actual Declared Upstream Commit |
|---|---|---|
| Canonical timestep | 0.002 s | 0.001 s |
| Gravity, all four models | 9.81 m/s² | 9.80665 m/s² |
| Ball radius, advanced/full-body/upper-body | 0.02135 m | 0.021335 m |
| Ball mass, advanced/full-body/upper-body | 0.0459 kg | 0.04593 kg |
| Advanced inner ball-detail radius | 0.0213073 m | 0.021292329999999998 m |

At the declared commit, `src/shared/python/core/physics_constants.py:52` defines gravity 9.80665; lines 69–81 define mass 0.04593 and radius 0.04267/2. `src/shared/python/core/constants.py:99` defines timestep 0.001. The upstream canonical XML module interpolates `_TIME_STEP` and `_GRAVITY`; the other modules interpolate the corresponding ball/gravity constants. These are actual runtime source operands, not comments.

**Impact:** Hashes correctly identify the vendored bytes, but they do not establish that those bytes came from the stated upstream source revision. A reader reconstructing the supposedly pinned model can get different dynamics and integration settings. The timestep discrepancy is a factor of two. The joint names, axes, control ranges, and coordinate counts are unaffected by the isolated parameter differences found here; this finding does **not** assert the displayed joint-map rows are wrong. No measured trajectory error is claimed.

**Reproduction:** Read source with `git -C /workspace/UpstreamDrift show <pin>:<upstream_path>` for each manifest entry. Parse the module AST, locate the assignment named by `upstream_symbol`, and render its f-string using the verified constants above. All formatted operands in these four strings are simple names. Compare stripped text against `snapshot_path`. The differences were isolated to the table above; no whole upstream module was imported or executed.

A compact read-only reproduction after setting `pin` to the declared SHA:

```python
import ast, json, subprocess, difflib
from pathlib import Path
manifest = json.loads(Path("data/upstreamdrift_golf_models/manifest.json").read_text())
pin = manifest["upstream_commit"]
values = dict(_TIME_STEP=.001, _GRAVITY=9.80665, _BALL_MASS=.04593,
              _BALL_RADIUS=.04267/2, _BALL_RADIUS_INNER=(.04267/2)*.998)
for item in manifest["mujoco_models"]:
    text = subprocess.check_output([
        "git", "-C", "/workspace/UpstreamDrift", "show",
        pin + ":" + item["upstream_path"],
    ]).decode()
    expr = next(n.value for n in ast.parse(text).body
                if isinstance(n, ast.Assign) and any(
                    isinstance(t, ast.Name) and t.id == item["upstream_symbol"]
                    for t in n.targets))
    assert all(isinstance(n.value, ast.Name) and n.value.id in values
               for n in ast.walk(expr) if isinstance(n, ast.FormattedValue))
    actual = eval(compile(ast.Expression(expr), "<xml-fstring>", "eval"),
                  {"__builtins__": {}}, values)
    vendored = Path(item["snapshot_path"]).read_text()
    print(item["id"], "\n".join(difflib.unified_diff(
        vendored.strip().splitlines(), actual.strip().splitlines(), n=0)))
```

**Correction:** Regenerate snapshots from the complete declared upstream revision, including its constants, or identify the true source revision and explicitly record intentional parameter overrides. Bind the transformation recipe and every imported constant source, not only snapshot hashes. Then regenerate maps and verify numerical settings against the source. An unchanged self-consistency hash check cannot detect this origin mismatch.

### INT-02: A SHA-256 Digest Is Described as a Signature

**Severity: Low. Confidence: High; localized technical wording.**

`models/programming/index.qmd:91` calls the provenance metadata “Cryptographic SHA-256 signatures.” The linked `provenance.qmd` correctly labels its values cryptographic digests. SHA-256 alone is an unkeyed digest: anyone who can alter bytes can calculate a new matching digest. It does not provide a signer's identity or signature verification. A separately verified build attestation may provide an authenticated provenance assertion, but it is not the same object as these hexadecimal input hashes.

**Correction:** Say “SHA-256 digests and recorded build-attestation provenance.” Explain which mechanism authenticates the provider and which checks only identify content. This is not evidence that the recorded GitHub attestation is invalid; this lane did not reverify that external attestation.

### INT-03: The Tools Catalog's Claimed Program-Record Link Has No Source Anchor

**Severity: Low. Confidence: High for source defect; rendered browser behavior not exercised.**

`repositories/tools.qmd:65` links to `../models/programming/programs.html#program-rate_of_closure`. The destination is a table, whose rate-of-closure row is at `models/programming/programs.qmd:87`. There is no matching explicit identifier, heading, or HTML anchor in that source; `generate_programs` emits plain table rows (`src/affine_control/programming_companion/catalog_generator.py:358` through 375). A fragment on a table-cell program ID is not automatically generated by ordinary Quarto heading-ID rules.

**Impact:** The link identifies the program catalog but does not reliably take the reader to the promised individual provenance record. This is a traceability/navigation defect, not a scientific calculation error.

**Correction:** Generate stable row/program anchors or link to the table without claiming a specific anchored record. Add a rendered-fragment check for program-record links. Do not replace the link with an invented runtime surface; the manifest currently does not publish program-level surface lists.

## Model-Map Checks That Passed

Read both map wrapper pages (159 and 89 lines), all three included generated QMD tables (190, 47, 51 lines), and the source manifests/generator logic relevant to the checks below.

- `/workspace/review-venv/bin/python -m scripts.generate_urdf_golf_map --upstream /workspace/UpstreamDrift --check` exited 0. The generator verifies the two pinned URDF byte digests, byte identity, all joint rows, local axes and limits against `8cf45c0a986bca8c5fe414ab2858925a4dcd9a26`. The table's 43 revolute/four fixed joints and thorax-to-club fixed attachment path agree with this source. It explicitly distinguishes XML order from native engine coordinate order and does not claim a Drake root configuration size.
- `/workspace/review-venv/bin/python -m scripts.generate_golf_model_maps --simscape-only --check` exited 0. This verifies table correspondence to the vendored Simscape specification, not the underlying experimental log residuals.
- Independently counted coordinates directly from all four vendored MJCF XML trees. Counts matched the generated tables: canonical `(nq,nv,nu,neq)=(26,25,19,1)`; advanced `(42,40,28,3)`; full-body `(29,27,15,3)`; upper-body `(17,16,10,1)`. All four snapshot digests matched their local manifest despite INT-01.
- The complete MuJoCo generator check initially could not execute because `mujoco` was absent. After the parent installed MuJoCo 3.4.0, `/workspace/review-venv/bin/python -m scripts.generate_golf_model_maps --check` exited 0 and reported the projection current. This verifies the generated table against the compiled vendored snapshots, including native map extraction; it does not resolve the upstream-origin mismatch in INT-01 or validate physical equality-constraint behavior.
- Checked the grasp-map dimensions and equal-split/null-space formulation: with hand locations centered at their midpoint, equal force/couple allocation is a right inverse and the six split coordinates describe the internal-wrench kernel. Pose-estimator included-angle versus anatomical-coordinate distinctions are explicitly stated. No new mathematical contradiction was established in those passages.

## Programming Catalog and Provenance Checks

Read/screened all seven `models/programming/*.qmd` pages (709 lines total): index, engines, features, programs, workflows, provenance, freshness. Checked tables as projections of the active snapshot rather than interpreting maturity labels as proof of algorithm correctness.

Executed checks:

- `/workspace/review-venv/bin/python -m scripts.check_companion_pins`: passed; 29 commits across 69 route links, active `d56e3709e65a01f70dbd1a8db86856a160a8559d`.
- `/workspace/review-venv/bin/python -m scripts.generate_companion_freshness --check`: passed.
- Recomputed active manifest and schema SHA-256 digests against `active-lock.json`: both matched.
- Counted active manifest records: 85 programs, 71 features, 15 workflows, five engines, matching the public catalog.
- Recomputed every one of the eleven `provenance.qmd` source-input digests from `git show d56e...:<path>` in UpstreamDrift: all matched. This establishes input-content correspondence to available Git objects, not attestation authenticity or workflow success.
- Publication state and blocker text match the provider manifest. The catalog visibly says draft, 13/17 capabilities unqualified, 16/20 documentation records not current, 71 programs without governed documentation, and a screenshot-slice gap. These are appropriate disclosures, not hidden evidence of readiness.

The programs table's “not published” surface entries correspond to the absence of a program-level surface list in this schema. Feature-level surfaces do exist and are shown separately. It would be incorrect to infer that all apps lack interfaces, or to invent a per-program surface list without a declared join rule. The generic `core` fallback for `engine_id: null` should be read as catalog grouping, not proof that each non-engine utility runs a core physics solver. Workflow availability is a provider declaration; this lane did not execute all fifteen workflows or infer deterministic success from their listing.

The freshness dashboard exposes review dates/due dates, including some already past due on this review date. Its generation check confirms correspondence to the ledger, not that every listed historical review remains current or that a later revision was examined. “Review required” entries explicitly remain unqualified. No pin was advanced as part of this review.

## Repository Catalog Correspondence

Read technical/catalog prose in all seven sources: `repositories.qmd` (207 lines), `repositories-2d-model.qmd` (93), `repositories-3d-model.qmd` (145), `repositories-drake.qmd` (88), `repositories-pinocchio.qmd` (87), `repositories-models.qmd` (89), and `tools.qmd` (632). Repeated HTML/navigation scaffolding was screened rather than treated as a mathematical proof.

Checked all 36 declared Tools implementation-path rows using read-only `git cat-file -e f0112a4b76ff904c88733532c55bfbfc2d115e5c:<path>` in `/workspace/Tools`: every path exists at the stated pin. This supports path inventory, not executable launch success, web/desktop numerical equivalence, GUI maturity, or empirical validity. The catalog's counted interfaces include separate launch surfaces, so 36 interface rows do not imply 36 independent scientific algorithms. Rate-of-closure program linkage has the specific fragment defect in INT-03.

The 2D/Drake/Pinocchio pages correctly direct readers to directories in UpstreamDrift and to the provider catalog; generic engine/model descriptions do not establish cross-engine output parity. The 3D page's specific historical pin `98165272f404e6752ec573e05e30a0def7562e0d` was unavailable for reliable object/source inspection in this lane, so its exact version-specific startup, submodule, API, and platform assertions are not certified here. Lack of a local object is not proof the remote commit or linked files do not exist. Current or other pinned source agreement cannot establish facts at that unavailable historical revision.

## Remaining Limits

This is 2,586 lines of catalog/map source coverage at mixed depth, plus the targeted source comparisons above. It closes inventory gaps for these source families but is not a deep proof of every imported model or app. Missing work includes full physical Simscape sensor-log reproduction, cross-engine loading/parity, all launcher execution, external attestation revalidation, every workflow's artifact verification, deployed fragment/browser checks, and scientific validation of the programs behind catalog rows. The declared draft/unqualified boundaries remain material.
