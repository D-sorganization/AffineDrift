# AD-J-01: Re-Pin the Whole-Body Control Reference; It Reports a Fixed Controller as Broken on "Current Main"

| Field                    | Value                                                                                                                 |
| ------------------------ | --------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-J-01`                                                                                                             |
| Severity                 | Medium                                                                                                                |
| Category                 | docs-vs-code                                                                                                          |
| Auditor Confidence       | Confirmed-By-Reading                                                                                                  |
| Independent Verification | Not independently re-verified                                                                                         |
| Domain                   | [AD-J](../domains/AD-J.md) — Technology Reviews, Model/Engine Pages, Companion Pages and Cross-Repository Consistency |
| Suggested Issue Template | Bug report                                                                                                            |
| Suggested Labels         | `bug`                                                                                                                 |
| Size                     | S                                                                                                                     |
| Suggested Assignee       | Low-level agent                                                                                                       |
| Wave                     | 2                                                                                                                     |
| Depends On               | `AD-J-02`                                                                                                             |
| Related                  | `AD-J-07`                                                                                                             |
| Shares Files With        | `AD-J-06`, `AD-J-08`, `AD-J-11`, `AD-L-06`                                                                            |
| Owner Decision Needed    | No                                                                                                                    |
| Prior Coverage           | none                                                                                                                  |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                        |

## Locations

- `articles/upstreamdrift-whole-body-control.qmd` (lines 14)
- `data/companion/pins.json`
- `models/programming/freshness.qmd`

## Problem

The page (status `available`, last reviewed 2026-11-11, pin `3afe09c1`) tells readers that on "current main"
the hierarchical QP visits priority levels in the wrong order, that the friction coefficient is hard-coded,
that the dynamics equality constrains all `n_v` rows, and that they should "wait for PR #15025". PR #15025 merged
on 2026-11-12, one day after the page was written. At UpstreamDrift HEAD four of the page's statements about the
controller are no longer true, and a fifth (the order of torque clipping) was never true, even at the pin.

## Evidence

Page text:

```text
articles/upstreamdrift-whole-body-control.qmd:31
... On **current main**, hierarchical levels are visited in **descending numeric `Task.priority`** while
`task.py` documents **0 = highest**—treat hierarchical solutions as unreliable until that PR merges.

:46  with **`n_v` rows**—all degrees of freedom, including actuated joints—using only the **linear** ...
:54  then clipped to `torque_limits` if configured (`_extract_solution_from_x`).
:58  ... Tangential forces use a **four-sided pyramid** with coefficient **`mu = 0.5`** hard-coded in
     `_build_inequality_constraints` (not a circumscribed cone factor). ...
:64  On main, `_solve_hierarchical` iterates `sorted(priority_groups.items(), reverse=True)`, so larger
     integers are processed first—**opposite** the docstring convention. Prefer weighted mode or wait for
     PR #15025 before trusting cascade results.
```

Upstream PR state (read-only `gh api repos/D-sorganization/UpstreamDrift/pulls/15025`):

```text
closed  true  2026-11-12T21:35:24Z  fix(robotics): WBC contact torques and hierarchical priorities (#15012)
```

UpstreamDrift HEAD (`06eb3654`), `src/robotics/control/whole_body/wbc_controller.py`:

```python
# :476  ascending priority, i.e. 0 first, matching task.py "0 = highest"
for _priority, tasks in sorted(priority_groups.items(), key=lambda kv: kv[0]):
# :632-633  dynamics equality docstring
#   Only the unactuated floating-base rows are constrained here (tau = 0).
#   Actuated rows are left free so recovered torques are not forced to zero.
# :64-65  configuration fields that the page's table does not list
friction_coeff: float = 0.5
max_contact_force: float = 10000.0
# :705  friction is configurable and uses an inscribed pyramid
mu_inscribed = self._config.friction_coeff / float(np.sqrt(2.0))
# :716  Inscribed pyramid faces: |f_x| + |f_y| <= sqrt(2) * mu_inscribed * f_z = mu * f_z
```

Torque extraction, identical at the page's pin (`3afe09c1`, file lines 714-723, fetched read-only) and at HEAD
(`:839-848`):

```python
# Compute torques: tau = M @ qdd + nle - J_c^T @ f_c
tau = M @ qdd + nle
if self._config.torque_limits is not None:
    tau = np.clip(tau, -self._config.torque_limits, self._config.torque_limits)
if contact_forces is not None and self._contact_jacobians:
    for i, J_c in enumerate(self._contact_jacobians):
        ...
        tau -= J_c.T @ f_c
```

At the pin the page was accurate about ordering and friction (`pinfetch/wbc_controller.py.3afe09c1:412`
`sorted(priority_groups.items(), reverse=True)`, `:580` `mu = 0.5  # Default friction coefficient`).

## Why It Is Wrong

1. "Current main" and "until that PR merges" are time-relative claims that became false on 2026-11-12.
2. Priority order at HEAD is ascending (0 first), which is the documented convention; the page says the opposite.
3. The dynamics equality at HEAD constrains only the floating-base rows; the page says all `n_v` rows.
4. Friction is a `WBCConfig.friction_coeff` field (default 0.5) applied through an inscribed pyramid
   `|f_x| + |f_y| ≤ μ f_z`; the page says it is hard-coded and gives no pyramid scaling.
5. The clip is applied to `M q̈ + nle` **before** the contact term is subtracted, so the returned torque is
   `clip(M q̈ + nle) − Σ Jᵀf`, not `clip(M q̈ + nle − Σ Jᵀf)` as the page's sentence order states. The returned
   torque can therefore exceed `torque_limits`. (Whether the code order is intended is an UpstreamDrift question;
   see Open Questions.)

Refutation attempt: the page does carry a pin and a warning callout, so a careful reader knows it is a snapshot.
But the body repeatedly says "current main"/"on main", the callout is titled "Pending Fix", and
`data/companion/pins.json` lists pin `3afe09c1` as `review-required` with no review date, so nothing prompts an update.

## Impact

A reader evaluating UpstreamDrift's whole-body controller from this page will avoid the hierarchical mode
(the default, `use_hierarchical = True`) on the strength of a bug that has been fixed for six weeks, will look
for a hard-coded friction constant that is now a configuration field, and will mis-model the feasible set
(all-row vs floating-base-row dynamics equality changes which accelerations the QP admits). The page also
carries `evidence-rung: "qualified-simulation"` (see AD-J-11).

## Fix Specification

1. In `articles/upstreamdrift-whole-body-control.qmd`, re-pin to a current protected-`main` UpstreamDrift commit
   (at the time of this audit `06eb3654b6e3d92c4af002e5fe4f95a20a7621c1`): update `upstream-pin`, the commit link
   on line 27, `date-modified`, `last-reviewed`, the `abstract` and `key-takeaways`.
2. Delete the "Pending Fix for Contact Torques and Hierarchy" callout (lines 28-32). Replace it with a short
   history note: "Before UpstreamDrift PR #15025 (merged 2026-11-12) hierarchical levels were visited in descending
   numeric priority and the dynamics equality constrained every row; results produced with earlier revisions
   should be re-run."
3. Line 46: replace "with **`n_v` rows**—all degrees of freedom, including actuated joints—" with: "on the
   **unactuated floating-base rows only** (`WBCConfig.floating_base_dofs`, inferred from the engine when `None`);
   actuated rows are left free and their torques are recovered after the solve".
4. Lines 48-54: state the code order exactly: "`τ₀ = M q̈ + nle` is clipped to `torque_limits` if configured, and
   the contact term `Σ Jᵀf` is subtracted afterwards, so the returned `τ` is not itself bounded by `torque_limits`."
5. Line 58 and key-takeaway line 14: replace the hard-coded statement with: "Tangential forces use an inscribed
   four-face pyramid `|f_x| + |f_y| ≤ μ f_z` with `μ = WBCConfig.friction_coeff` (default 0.5)."
6. Section "Task Priority Convention": replace the second paragraph (line 64) with: "`_solve_hierarchical`
   iterates levels in ascending numeric priority, so priority 0 is solved first, as documented."
7. Configuration table (lines 67-74): add rows `floating_base_dofs | None (inferred)`, `friction_coeff | 0.5`,
   `max_contact_force | 10000.0 N`; remove the free-text "Contact force bounds" row.
8. Refresh `data/companion/pins.json` with `python3 scripts/check_companion_pins.py --write` (it refreshes routes
   and adds new pins), set the new pin's review fields per AD-J-06, then regenerate the freshness page with
   `python3 scripts/generate_companion_freshness.py` (do not hand-edit generated `models/programming/freshness.qmd`).
9. If the article is bound by a `data/trust/*.json` evidence path, run
   `python3 -m scripts.regenerate_claim_audit_evidence` and commit the result. Ship a change fragment.
10. Do **not** keep the phrase "current main" anywhere on a pinned page; write "at the pinned commit".

## Tests to Add

- `tests/test_upstreamdrift_pinned_pages.py::test_pinned_pages_do_not_claim_current_main` — for every
  `articles/upstreamdrift-*.qmd` and `pages/upstreamdrift-*.qmd` with an `upstream-pin` front-matter key, assert the
  body contains none of the case-insensitive phrases `current main`, `on main`, `until that PR merges`,
  `wait for PR`. Expected: zero matches (this test fails today on the WBC page and on
  `articles/upstreamdrift-learning-analytics.qmd:96`).
- Extend the source-contract mechanism used for the physics page (AD-J-02) with a WBC contract: required
  substrings at the new pin in `src/robotics/control/whole_body/wbc_controller.py`:
  `sorted(priority_groups.items(), key=lambda kv: kv[0])`, `friction_coeff: float = 0.5`,
  `Only the unactuated floating-base rows are constrained here`.

## Acceptance Criteria

- [ ] The page's pin is a commit that contains PR #15025, and no sentence refers to "current main".
- [ ] Priority order, dynamics-equality rows, friction model and torque-clip order on the page match the pinned source lines cited next to them.
- [ ] The configuration table lists `floating_base_dofs`, `friction_coeff` and `max_contact_force`.
- [ ] `python3 scripts/check_companion_pins.py` passes and `models/programming/freshness.qmd` is regenerated.
- [ ] The new phrase test passes.

## Size and Dependencies

S for the page (<100 changed lines). The contract test depends on AD-J-02 step 4 (generalised contract checker).
Do the re-pin together with AD-J-07 and the humanoid-balance page, which share pin `3afe09c1`.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
