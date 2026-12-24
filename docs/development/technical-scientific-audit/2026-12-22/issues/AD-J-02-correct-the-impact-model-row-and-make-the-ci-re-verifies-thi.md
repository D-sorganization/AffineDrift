# AD-J-02: Correct the Impact-Model Row and Make the "CI Re-Verifies This Pin" Claim True

| Field                    | Value                                                                                                                 |
| ------------------------ | --------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-J-02`                                                                                                             |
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
| Related                  | `AD-J-01`                                                                                                             |
| Shares Files With        | `AD-J-11`, `AD-L-06`                                                                                                  |
| Owner Decision Needed    | No                                                                                                                    |
| Prior Coverage           | none (ST-02 and ST-04 on the same page are fixed)                                                                     |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                        |

## Locations

- `articles/upstreamdrift-physics-models.qmd` (lines 181, 31)
- `data/upstreamdrift/physics_models_contract.json`

## Problem

The implementation inventory says the rigid-body impact solve leaves the club's angular velocity unchanged.
The code updates it, at the page's pinned commit and at HEAD. The page also says "Every equation below is quoted
from UpstreamDrift source … CI re-verifies this pin", but the CI contract checks four source files for ten
substrings (putting and flight); none of the impact, gear-effect, flight-catalogue or injury rows is verified,
which is how the false row survived.

## Evidence

```text
articles/upstreamdrift-physics-models.qmd:31
**State: Implementation inventory.** Every equation below is quoted from UpstreamDrift source at commit
[`4a1c5f43`](...) (protected `main` on 2026-11-16). CI re-verifies this pin with
`python3 -m scripts.check_upstreamdrift_physics_models`. ...

articles/upstreamdrift-physics-models.qmd:181
| Rigid-body solve | scalar effective mass $1/(1/M + r^2/I)$; club $\boldsymbol\omega$ unchanged | full inertia-tensor impulse in site derivation |
```

Source at the page's pin (`src/shared/python/physics/impact_model/models.py` at `4a1c5f43`, fetched read-only,
lines 214-219); HEAD is identical at lines 275-280:

```python
club_spin = pre_state.clubhead_angular_velocity.copy()
club_moi = float(pre_state.clubhead_moi)
if club_moi > 0.0:
    r_contact = impact_offset_vector_3d(pre_state)
    if float(np.dot(r_contact, r_contact)) > 1e-12:
        club_spin = club_spin + np.cross(r_contact, -impulse) / club_moi
```

Reproduction at UpstreamDrift HEAD (`../evidence/AD-J/impact_probe.py.txt`):

```python
import numpy as np
from src.shared.python.physics.impact_model.models import RigidBodyImpactModel
from src.shared.python.physics.impact_model.types import ImpactParameters, PreImpactState

n = np.array([np.cos(np.radians(10.5)), 0.0, np.sin(np.radians(10.5))])
for offset in (np.array([0.0, 0.0]), np.array([0.02, 0.0])):
    pre = PreImpactState(
        clubhead_velocity=np.array([45.0, 0.0, 0.0]), clubhead_angular_velocity=np.zeros(3),
        clubhead_orientation=n, ball_position=np.zeros(3), ball_velocity=np.zeros(3),
        ball_angular_velocity=np.zeros(3), impact_offset=offset,
    )
    post = RigidBodyImpactModel().solve(pre, ImpactParameters())
    print("offset[m]", offset, "club_omega_post[rad/s]", np.round(post.clubhead_angular_velocity, 3))
```

```text
offset[m] [0. 0.] club_omega_pre [0. 0. 0.] club_omega_post[rad/s] [0. 0. 0.] |d omega| 0.0
offset[m] [0.02 0.  ] club_omega_pre [0. 0. 0.] club_omega_post[rad/s] [-19.343   0.    128.73 ] |d omega| 130.176
```

CI contract coverage (`data/upstreamdrift/physics_models_contract.json`, `upstream_source_checks`, 4 entries):
`g1_roll_slope` (`putting_dynamics/solver.py`), `g4_penner_lift` (`physics/flight_models.py`), `g6_spin_decay`
(`core/physics_constants.py`), `g3_putting_friction_defaults` (`putting_dynamics/friction.py`). No entry names any
file under `physics/impact_model/` or `injury/`.

Two further staleness points on the same page:

- HEAD adds an alternative rigid-contact gear law, `ImpactParameters.rigid_gear_head`
  (`src/shared/python/physics/impact_model/types.py:153-166`, `rigid_gear.py:1-10`: "both solved by
  `physics.rigid_contact.solve_rigid_contact` with the head's full inertia tensor"). The page's "MISMATCH (G7, G8)"
  callout still presents the heuristic as the only gear path.
- The page cites UpstreamDrift #15010 and #15011 as open trackers five times (lines 80, 115, 152, 197, 216). Both
  are closed (#15010 on 2026-11-18, #15011 on 2026-11-11, read-only `gh api`). The site-file contract **requires**
  the strings `#15010` and `#15011` to remain on the page, so the checker currently enforces the stale reference.

## Why It Is Wrong

For an impulse `J` applied to the ball at contact offset `r` from the head's centre of mass, the head receives
`−J` and its angular velocity changes by `Δω = I⁻¹ (r × (−J))`. The code implements exactly this with a scalar
`I` (`club_spin + np.cross(r_contact, -impulse) / club_moi`). "Club ω unchanged" is false for every off-centre
strike; a 20 mm offset at 45 m/s produces about 130 rad/s. The difference from the site derivation is the scalar
(isotropic) inertia, not a missing angular update.

Refutation attempt: checked whether the row might describe a different entry point (`ImpactSolverAPI`); it calls
the same `RigidBodyImpactModel.solve`. Checked the pin: same lines. Checked for a caveat on the page: none.

## Impact

Anyone comparing AffineDrift's impact derivations with UpstreamDrift output from this inventory will attribute a
discrepancy to "no head rotation" that does not exist and will miss the real difference (scalar MOI). The
"CI re-verifies" sentence gives the whole inventory a verification status that only the putting and flight rows have.

## Fix Specification

1. `articles/upstreamdrift-physics-models.qmd:181`: replace the middle cell with
   "scalar effective mass $1/(1/M + r^2/I)$; club $\boldsymbol\omega$ updated by $\Delta\boldsymbol\omega = (\mathbf r\times(-\mathbf J))/I$ with a **scalar** head MOI"
   and the right cell with "full inertia-tensor impulse in site derivation (anisotropic $\mathbf I^{-1}$)".
2. In the "MISMATCH (G7, G8)" callout add one sentence: "From UpstreamDrift #15443 an opt-in rigid-contact gear
   law (`ImpactParameters.rigid_gear_head`) solves the offset strike with the head's full inertia tensor; the
   heuristic remains the default." Only add this if the page is re-pinned to a commit that contains
   `rigid_gear.py` (HEAD does; `4a1c5f43` does not have `rigid_gear_head` — verify with the checker in step 4).
3. Line 31: change "CI re-verifies this pin" to "CI re-verifies the rows listed in
   `data/upstreamdrift/physics_models_contract.json`" until step 4 lands; after step 4 the original wording is acceptable.
4. Extend `data/upstreamdrift/physics_models_contract.json` `upstream_source_checks` (all strings verified
   present at UpstreamDrift HEAD `06eb3654`; re-verify at whichever commit is pinned):
   - `{"id": "g7_impact_club_spin", "path": "src/shared/python/physics/impact_model/models.py", "required_substrings": ["club_spin = club_spin + np.cross(r_contact, -impulse) / club_moi"]}`
   - `{"id": "g8_gear_defaults", "path": "src/shared/python/physics/impact_model/types.py", "required_substrings": ["friction_coefficient: float = 0.4", "gear_effect_factor: float = 0.5", "gear_effect_h_scale: float = 350.0", "gear_effect_v_scale: float = 150.0"]}`
   - one entry per remaining table on the page (flight-model catalogue constants, injury bands), using the exact
     constant-definition lines; a row that cannot be bound to a substring must be marked "read, not CI-verified" in the page.
5. In `site_file_checks` for the page, replace required substrings `"#15010"`, `"#15011"` with a forbidden
   substring `"club $\\boldsymbol\\omega$ unchanged"`, and reword the five "Tracker:" sentences to
   "Tracked in UpstreamDrift #15010 (closed 2026-11-18); the mismatch described here is still present at the pinned commit"
   — but only after confirming each mismatch at the new pin (the capture-rule constants, the 1.83 m/s
   release speed and the heuristic injury bands were still present at HEAD when audited; the ~22 yd flight spread was not re-measured).
6. Run `python3 -m scripts.check_upstreamdrift_physics_models`; if `data/trust/*.json` binds the page or the
   contract, run `python3 -m scripts.regenerate_claim_audit_evidence`. Ship a change fragment.

## Tests to Add

- `tests/test_upstreamdrift_physics_models_contract.py::test_every_page_table_has_a_source_check` — parse the page's
  second-level headings that contain a table ("Putting", "Ball Flight", "Impact and Gear Effect", "Injury …") and
  assert the contract has at least one `upstream_source_checks` entry whose `path` lies under the module named in
  that section. Expected to fail today for the impact and injury sections.
- `tests/test_upstreamdrift_physics_models_contract.py::test_impact_row_states_club_spin_update` — assert the page
  contains `updated by` in the "Rigid-body solve" row and does not contain `unchanged` in that row.

## Acceptance Criteria

- [ ] The "Rigid-body solve" row states that club angular velocity is updated with a scalar MOI.
- [ ] `physics_models_contract.json` has at least one source check per table on the page, and
      `python3 -m scripts.check_upstreamdrift_physics_models` passes against the pinned commit.
- [ ] No sentence presents #15010 or #15011 as an open tracker.
- [ ] The contract no longer requires the literal strings `#15010`/`#15011`.

## Size and Dependencies

S–M (page edits < 30 lines; contract + two tests ≈ 120 lines). Independent of other findings; AD-J-01's
contract test reuses the checker.

## Reproduction Scripts

- [`impact_probe.py.txt`](../evidence/AD-J/impact_probe.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
