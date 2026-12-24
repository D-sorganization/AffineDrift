# AD-J-05: Correct the JaxSim Base-Velocity Row on the Conventions Page

| Field                    | Value                                                                                                                 |
| ------------------------ | --------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-J-05`                                                                                                             |
| Severity                 | Medium                                                                                                                |
| Category                 | scientific-accuracy                                                                                                   |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                  |
| Independent Verification | Not independently re-verified                                                                                         |
| Domain                   | [AD-J](../domains/AD-J.md) — Technology Reviews, Model/Engine Pages, Companion Pages and Cross-Repository Consistency |
| Suggested Issue Template | correction                                                                                                            |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                            |
| Size                     | S                                                                                                                     |
| Suggested Assignee       | Low-level agent                                                                                                       |
| Wave                     | 2                                                                                                                     |
| Depends On               | None                                                                                                                  |
| Related                  | None                                                                                                                  |
| Shares Files With        | `AD-J-11`                                                                                                             |
| Owner Decision Needed    | No                                                                                                                    |
| Prior Coverage           | overlaps TP-01 (partly fixed)                                                                                         |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                        |

## Locations

- `SPEC.md` (lines 75, 75-76)
- `data/upstreamdrift/canonical_v2_page_contract.json`
- `pages/upstreamdrift-conventions.qmd` (lines 61, 78)
- `scripts/core_theory_figures/common.py` (lines 144-149)

## Problem

The conventions table says the JaxSim backend's base velocity is "Backend default **mixed**: body angular + world
linear at COM". Three parts are wrong. The UpstreamDrift backend selects JaxSim's **Inertial** representation and
refuses any other. JaxSim's Mixed representation has its angular part in **world** axes, not body axes. Its linear
part is the velocity of the base-link origin, not the centre of mass.

## Evidence

UpstreamDrift at the page's pin `c8814a1b` (read-only fetch) and at HEAD:

```python
# velocity_conventions.py:56 at the pin (HEAD: alias of SPATIAL_WRENCH_REPRESENTATION = INERTIAL)
CANONICAL_VELOCITY_REPRESENTATION = VelocityRepresentation.INERTIAL
# jaxsim_backend.py __init__ at the pin, message at :52 (HEAD: same check against SPATIAL_WRENCH_REPRESENTATION)
raise ValueError("JaxSimBackend normalizes to the suite canonical convention")
# jaxsim_backend.py:436-437 at the pin
if self._convention.velocity_representation == VelocityRepresentation.INERTIAL:
    return self._apis.common.VelRepr.Inertial
```

JaxSim `api/common.py:144-149` (0.9.0, the version UpstreamDrift's extra requires, and identical in 0.10.0):

```python
case VelRepr.Mixed:
    W_H_OW = W_H_O.at[..., 0:3, 0:3].set(jnp.eye(3))   # rotation replaced by identity
    if not is_force:
        OW_Xv_W = Adjoint.from_transform(transform=W_H_OW, inverse=True)
```

JaxSim `../evidence/AD-J/data.py.txt:36-39` documents the stored base velocities as "in inertial-fixed representation".
`VelRepr.Mixed` is only the default argument of `JaxSimModelData.build` (`../evidence/AD-J/data.py.txt:75`).

Numerical check (`../evidence/AD-J/mixed_repr.py.txt`; base rotated 90° yaw and 30° pitch at p = (1, 2, 0.5) m, base-point
velocity (3, 0, 0) m/s, world angular velocity (0, 0, 10) rad/s; `[linear; angular]`):

```text
inertial [v;w] [ 23. -10.   0.   0.   0.  10.]
mixed    [v;w] [ 3.  0.  0.  0.  0. 10.]
body     [v;w] [ 0.       -2.598076  1.5      -0.        5.        8.660254]
mixed angular == world omega: True | == body omega (page's description): False
```

Second item, line 102: "UpstreamDrift `SPEC.md` uses `ẋ = f(x) + g(x)u` (lowercase g)". True at the pin
(`SPEC.md:75`). At HEAD `SPEC.md:75-76` reads `xdot = f(x) + G(x)u` with "lowercase `g(q)` is reserved for gravity".

## Why It Is Wrong

With base pose `(R, p)`, base-point velocity `v_p` and world angular velocity `ω`: Inertial is `(v_p + p×ω, ω)`;
Mixed is `(v_p, ω)`; Body is `(Rᵀv_p, Rᵀω)`. An adjoint built from a pure translation cannot rotate `ω`, so Mixed
angular velocity stays in world axes.

Refutation attempt: the wording comes from UpstreamDrift's own enum docstring at the pin
(`velocity_conventions.py:45-48`, "MIXED: Angular components are expressed in the base body frame … This matches
JaxSim's default"). The page copied it faithfully, but the docstring contradicts JaxSim's code, and the backend does
not use Mixed in any case.

## Impact

This page is the site's reference for moving states between engines. A reader who follows the row will rotate the
angular velocity by `R` when no rotation is needed, and will omit the `p×ω` term from the linear velocity. In the
example above that term changes the linear velocity from 3 m/s to 25 m/s.

## Fix Specification

1. `pages/upstreamdrift-conventions.qmd:78`, velocity cell, replace with:
   "UpstreamDrift selects JaxSim's **Inertial** representation (`VelRepr.Inertial`): `ω` in world axes, and `v_I = v_p + p×ω`, the velocity of the body-fixed point that coincides with the world origin".
2. Conversion cell of the same row: keep the `[angular; linear]` statement and add
   "To reach canonical-v2 `[v_world; ω_body]`: `v_world = v_I − p×ω`, `ω_body = Rᵀω`, then reverse the block order."
3. Add a table note: "JaxSim's **Mixed** representation (default of `JaxSimModelData.build`) is `(v_p, ω)`, both in
   world axes, at the base-link origin. It is not body-angular, and it is not a centre-of-mass velocity."
4. Line 102: "At the pinned commit `SPEC.md` writes `ẋ = f(x) + g(x)u`; later revisions use `G(x)u` and reserve
   lowercase `g(q)` for gravity, matching AffineDrift's NOTATION.md." If the page is re-pinned to HEAD, state only the `G(x)u` form.
5. Update `last-reviewed`, run `python3 -m scripts.check_upstreamdrift_conventions_page`, and regenerate claim-audit evidence.
6. Report the wrong MIXED docstring to UpstreamDrift as a separate issue (see Open Questions).

## Tests to Add

- `tests/test_check_upstreamdrift_conventions_page.py::test_jaxsim_row_names_inertial` — locate the table row that
  starts with `| **JaxSim**`; assert it contains `Inertial` and does not contain `body angular` or `at COM`. Fails today.
- `tests/test_check_upstreamdrift_conventions_page.py::test_jaxsim_conversion_formula` — with the numbers above,
  assert `v_I − p×ω == (3, 0, 0)` and `Rᵀω == (0, 5, 8.660254)` within 1e-6, and that the page contains the
  string `v_I − p×ω`.

## Acceptance Criteria

- [ ] The JaxSim row states Inertial as the representation in use and gives both conversion formulas.
- [ ] Mixed is described as world-axis `ω` with the velocity of the base-link origin.
- [ ] The input-map row names the commit its statement refers to.
- [ ] Both new tests pass.

## Size and Dependencies

S (< 20 page lines, about 40 test lines). Independent.

## Merged Report AD-M-04: Finish the Floating-Base Convention Reconciliation on the Conventions Page

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-04)

The page no longer contradicts itself about block order: it now says canonical-v2 base velocity is "linear then
angular" and that the JaxSim wrapper's `[angular; linear]` stack "reverses" it. What is still missing is the
second half of the original finding: the wrapper's angular block is expressed in the world frame
(`VelocityRepresentation.INERTIAL` → `VelRepr.Inertial`), whereas canonical-v2 prescribes body-frame angular
velocity. The JaxSim row still describes only the backend default ("mixed"), and the page still tells readers to
"Start from `canonical-v2`" for dynamics APIs. There is no executable conformance example.

### Evidence (AD-M-04)

`pages/upstreamdrift-conventions.qmd:61`: "- **`v`** (length `6 + n_j`): `[base_linear_world_m/s, base_angular_body_rad/s, joint_rates…]`".
`:78` (JaxSim row): "Backend default **mixed**: body angular + world linear at COM | Reads/writes `[angular; linear]` base velocity via `velocity_conventions`; that stack reverses canonical-v2 `[v_world; ω_body]`."
`:180`: "Canonical-v2 base `v`: **linear then angular** (`[v_world; ω_body]`), the reverse block order of `SPATIAL_JACOBIAN_ORDER`".
`grep -n -i "inertial\|VelRepr\|world-expressed" pages/upstreamdrift-conventions.qmd` returns nothing other than the gravity constant name.
Current UpstreamDrift checkout, `src/engines/physics_engines/jaxsim/jaxsim_backend.py:509-513`:
`if self._convention.velocity_representation == VelocityRepresentation.INERTIAL: return self._apis.common.VelRepr.Inertial`,
and `src/shared/python/engine_core/velocity_conventions.py:3-4`: "The suite stores six-dimensional floating-base
vectors in the canonical `SPATIAL_JACOBIAN_ORDER` order: angular rows first, then linear rows."

### Fix Specification (AD-M-04)

1. In the JaxSim row (line 78) add: at the cited pin the wrapper selects `VelRepr.Inertial` for the canonical setting, so both blocks are world-expressed; state the conversion `ω_body = Rᵀ ω_world` (R = base-to-world rotation from `q[3:7]`).
2. Add a four-row table "Named interfaces" directly under line 64: canonical-v2 document contract; `PhysicsEngine`/backend output; spatial Jacobian row order; native engine state — each with block order, linear frame, angular frame and reference point, each with a pinned link.
3. Replace line 186 ("Start from `canonical-v2` when reading dynamics APIs…") with wording that the document contract and the backend output differ at this pin and must be converted explicitly.
4. Add a small pure-NumPy function `canonical_v2_base_velocity_from_inertial(angular_world, linear_world, quat_wxyz)` to `src/tools/` with a test (below) and show its three lines on the page as the worked conversion.
5. Add the strings `"VelRepr.Inertial"` and `"ω_body = Rᵀ ω_world"` (or the exact wording chosen) to `page_required_substrings` in `data/upstreamdrift/canonical_v2_page_contract.json`.
6. File the upstream contract mismatch against UpstreamDrift separately; do not claim on this page that one array is accepted by every wrapper.

### Tests to Add (AD-M-04)

- `tests/tools/test_canonical_v2_base_velocity.py::test_nonidentity_orientation_distinguishes_frames`: base rotated 90° about +Z (`quat_wxyz = (√½, 0, 0, √½)`), `ω_world = (1, 0, 0)`, `v_world = (0, 2, 0)`; expect canonical-v2 base block `[0, 2, 0, 0, −1, 0]` (ω_body = Rᵀω_world = (0, −1, 0)). Closed form.
- `::test_identity_orientation_is_pure_block_swap`.
- Extend `tests/test_check_upstreamdrift_conventions_page.py::test_live_repo_page_satisfies_page_contract` implicitly through the new required substrings.

### Acceptance Criteria (AD-M-04)

- [ ] The page states the angular frame of every interface and gives the body/world conversion.
- [ ] The conformance example uses distinct linear and angular components at a non-identity orientation.
- [ ] `python3 -m pytest tests/test_check_upstreamdrift_conventions_page.py -m "not requires_network"` passes with the extended contract.
- [ ] No sentence on the page promises a single array accepted by all wrappers.

## Reproduction Scripts

- [`data.py.txt`](../evidence/AD-J/data.py.txt)
- [`mixed_repr.py.txt`](../evidence/AD-J/mixed_repr.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
