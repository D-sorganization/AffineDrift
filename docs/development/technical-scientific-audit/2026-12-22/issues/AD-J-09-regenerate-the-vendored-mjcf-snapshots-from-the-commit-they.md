# AD-J-09: Regenerate the Vendored MJCF Snapshots From the Commit They Claim

| Field                    | Value                                                                                                                 |
| ------------------------ | --------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-J-09`                                                                                                             |
| Severity                 | Medium                                                                                                                |
| Category                 | validation-gap                                                                                                        |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                  |
| Independent Verification | Not independently re-verified                                                                                         |
| Domain                   | [AD-J](../domains/AD-J.md) — Technology Reviews, Model/Engine Pages, Companion Pages and Cross-Repository Consistency |
| Suggested Issue Template | Bug report                                                                                                            |
| Suggested Labels         | `bug`                                                                                                                 |
| Size                     | M                                                                                                                     |
| Suggested Assignee       | Low-level agent                                                                                                       |
| Wave                     | 2                                                                                                                     |
| Depends On               | None                                                                                                                  |
| Related                  | None                                                                                                                  |
| Shares Files With        | None                                                                                                                  |
| Owner Decision Needed    | No                                                                                                                    |
| Prior Coverage           | overlaps INT-01 (still present; previously Medium, rated Low here because no published table changes)                 |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                        |

## Locations

- `data/upstreamdrift_golf_models/manifest.json` (lines 4)
- `data/upstreamdrift_golf_models/mujoco/advanced.xml` (lines 2, 354-361)
- `data/upstreamdrift_golf_models/mujoco/canonical.xml` (lines 2)
- `data/upstreamdrift_golf_models/mujoco/full_body.xml` (lines 2)
- `data/upstreamdrift_golf_models/mujoco/upper_body.xml` (lines 2)
- `manifest.json`
- `models/_generated/golf-model-maps-mujoco.qmd`
- `models/golf-model-maps.qmd` (lines 8)
- `src/tools/golf_model_map.py` (lines 112-126)
- `tests/test_golf_model_map_reference.py` (lines 16-21)

## Problem

The manifest attributes four MJCF snapshots to UpstreamDrift commit `625a16e6`. None of the four equals what that
commit produces. The checks compare each file only with a hash stored next to it, so they cannot detect this.

## Evidence

Snapshot compared with the MJCF string rendered from the named symbol (`../evidence/AD-J/mjcf_tables.py.txt`):

| Model      | Time step (snapshot / commit) | Gravity z        | Ball radius and mass                      | Joint names, ranges, axes, control ranges |
| ---------- | ----------------------------- | ---------------- | ----------------------------------------- | ----------------------------------------- |
| canonical  | **0.002 / 0.001**             | −9.81 / −9.80665 | same                                      | equal                                     |
| advanced   | 0.001 / 0.001                 | −9.81 / −9.80665 | 0.02135 / 0.021335 m; 0.0459 / 0.04593 kg | equal                                     |
| full_body  | 0.002 / 0.002                 | −9.81 / −9.80665 | 0.02135 / 0.021335 m; 0.0459 / 0.04593 kg | equal                                     |
| upper_body | 0.002 / 0.002                 | −9.81 / −9.80665 | 0.02135 / 0.021335 m; 0.0459 / 0.04593 kg | equal                                     |

At the commit, `_golf_swing_canonical_xml.py:37` is
`<option timestep="{_TIME_STEP}" gravity="0 0 -{_GRAVITY}" integrator="RK4"/>`, with values taken from the constants
modules. `extract_model_map` checks `digest != entry["content_sha256"]`; the manifest test checks the commit string
and that each file exists.

## Why It Is Wrong

A provenance record says "this file came from that commit". Here it did not. The digest proves only that the file has
not changed since someone hashed it.

Refutation attempt: checked whether the difference could be a later upstream change. The four modules are identical
at `625a16e6` and HEAD. The published joint tables are unaffected.

## Impact

The site's tables are correct today. Anyone who simulates from the vendored files gets a different time step (canonical)
and slightly different gravity and ball properties than UpstreamDrift. A real joint-level change could also pass unnoticed.

## Fix Specification

1. Add `scripts/refresh_golf_model_snapshots.py --upstream <path>`: require that the checkout's `git rev-parse HEAD`
   equals `upstream_commit`; for each entry load the module at `upstream_path`, read `upstream_symbol`, and write the
   string to `snapshot_path` with LF endings and one trailing newline; update `content_sha256`. Add `--check`, which
   compares without writing and exits 1 on any difference.
2. Run it for `625a16e6`, then `python3 -m scripts.generate_golf_model_maps`, then regenerate claim-audit evidence.
3. If an override is intended (for example `timestep="0.002"`), record it in the manifest entry as
   `"overrides": {"option.timestep": "0.002"}` and apply it in the script. Undeclared differences must fail.
4. Run `--check` in CI if an UpstreamDrift checkout is available there. If not, add
   `"verified_against_commit_on": "<date>"` to the manifest, written only by the script.

## Tests to Add

- `tests/test_golf_model_map_reference.py::test_snapshot_options_match_upstream_constants` — parse each snapshot and
  assert gravity z is `-9.80665` (tolerance 1e-9); canonical time step `0.001`; `ball_geom` size `0.021335` and mass
  `0.04593` in the other three. Fails today.
- `test_refresh_check_detects_edit` — use a temporary fake upstream module and one edited snapshot; expect exit code 1.

## Acceptance Criteria

- [ ] `--check` passes against a checkout of the declared commit, with every override declared.
- [ ] The joint tables in `models/_generated/golf-model-maps-mujoco.qmd` are unchanged by the refresh.

## Size and Dependencies

M (about 100 lines of script and tests, plus data). Independent.

## Merged Report AD-M-08: Reconcile the Vendored MJCF Snapshots With Their Declared Upstream Commit

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-08)

The model-map pages attribute four MJCF snapshots to UpstreamDrift commit `625a16e6897b88ab29fb5a64c65ecee820dd58f5`.
The snapshots carry gravity 9.81, canonical timestep 0.002 s, ball mass 0.0459 kg and radius 0.02135 m, whereas the
2026-12-02 review rendered the declared source symbols at that commit and obtained 9.80665, 0.001 s, 0.04593 kg
and 0.021335 m. The manifest records only content hashes of the vendored bytes, so its check cannot detect that
the bytes do not come from the stated revision. Nothing has changed.

### Evidence (AD-M-08)

`canonical.xml:2`: `<option timestep="0.002" gravity="0 0 -9.81" integrator="RK4"/>`.
`advanced.xml:354-361`: `<body name="ball" pos="0 0.20 0.02135">`, `mass="0.0459"`, `size="0.02135"`, `size="0.0213073"`.
`manifest.json`: `"upstream_commit": "625a16e6897b88ab29fb5a64c65ecee820dd58f5"`, entry keys
`id, title, upstream_path, upstream_symbol, snapshot_path, content_sha256` — no generator, constants or override record.

### Fix Specification (AD-M-08)

1. Add `scripts/regenerate_upstreamdrift_mjcf_snapshots.py --upstream <checkout>`: for each `mujoco_models` entry run `git -C <checkout> show <upstream_commit>:<upstream_path>`, parse the module with `ast`, find the assignment to `upstream_symbol`, resolve every `FormattedValue` name by reading the constant modules at the same commit (`src/shared/python/core/physics_constants.py`, `src/shared/python/core/constants.py`) with `ast.literal_eval` (never import or execute upstream code), render, and write the snapshot.
2. Extend the manifest schema with `rendered_constants` (name → value → source path and line at the pin) and `generator` (script path and version) per entry.
3. Regenerate the four snapshots and their `content_sha256`. If the owner prefers the current numbers, keep them only as an explicit `overrides` list in the manifest (name, upstream value, vendored value, reason) and show that list on `models/golf-model-maps.qmd`.
4. Add `--check` mode that fails on any byte difference and call it from the same place `scripts.generate_urdf_golf_map --check` is called.
5. Regenerate `models/_generated/golf-model-maps-mujoco.qmd`.

### Tests to Add (AD-M-08)

- `tests/test_regenerate_upstreamdrift_mjcf_snapshots.py::test_render_fstring_from_ast_without_import`: a temporary module with `X = f"<option timestep=\"{_TIME_STEP}\"/>"` and `_TIME_STEP = 0.001` renders `<option timestep="0.001"/>`.
- `::test_check_mode_flags_constant_drift`: snapshot with 0.002 against source 0.001 → non-zero exit naming the constant.
- `::test_manifest_requires_rendered_constants`.

### Acceptance Criteria (AD-M-08)

- [ ] `python3 -m scripts.regenerate_upstreamdrift_mjcf_snapshots --upstream <UD checkout with the pin> --check` exits 0.
- [ ] Every numeric difference from the pin is either gone or listed under `overrides` and displayed on the page.
- [ ] The manifest names its generator and the constant sources.

## Reproduction Scripts

- [`mjcf_tables.py.txt`](../evidence/AD-J/mjcf_tables.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
