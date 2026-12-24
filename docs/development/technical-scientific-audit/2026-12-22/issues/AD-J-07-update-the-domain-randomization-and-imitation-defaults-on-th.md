# AD-J-07: Update the Domain-Randomization and Imitation Defaults on the Learning-Analytics Page and in Volume 0

| Field                    | Value                                                                                                                 |
| ------------------------ | --------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-J-07`                                                                                                             |
| Severity                 | Low                                                                                                                   |
| Category                 | docs-vs-code                                                                                                          |
| Auditor Confidence       | Confirmed-By-Reading                                                                                                  |
| Independent Verification | Not independently re-verified                                                                                         |
| Domain                   | [AD-J](../domains/AD-J.md) — Technology Reviews, Model/Engine Pages, Companion Pages and Cross-Repository Consistency |
| Suggested Issue Template | Bug report                                                                                                            |
| Suggested Labels         | `bug`                                                                                                                 |
| Size                     | S                                                                                                                     |
| Suggested Assignee       | Low-level agent                                                                                                       |
| Wave                     | 3                                                                                                                     |
| Depends On               | None                                                                                                                  |
| Related                  | `AD-J-01`                                                                                                             |
| Shares Files With        | `AD-C-02`, `AD-J-11`, `AD-L-06`                                                                                       |
| Owner Decision Needed    | No                                                                                                                    |
| Prior Coverage           | none                                                                                                                  |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                        |

## Locations

- `articles/The_Geometry_of_Motion/quarto/vol0_ch12_machine_learning.qmd` (lines 433)
- `articles/upstreamdrift-learning-analytics.qmd` (lines 16)
- `tests/test_upstreamdrift_learning_analytics.py`

## Problem

Both pages say that UpstreamDrift randomizes gravity by default, and both attach the statement to "main". That was
true at the pinned commit `3afe09c1`. The default is now off, and mass randomization now also scales link inertias.

## Evidence

```text
upstreamdrift-learning-analytics.qmd:96   applies **independent uniform multipliers** per family on main:
upstreamdrift-learning-analytics.qmd:104  | **gravity magnitude** | **9.5–10.1 m/s²** with `randomize_gravity=True` |
vol0_ch12_machine_learning.qmd:433        ... audited on main ... when `randomize_gravity=True` (default). That
    contradicts the correlated-parameter guidance above unless you disable gravity randomisation ...
```

UpstreamDrift HEAD, `src/learning/sim2real/domain_randomization.py`:

```python
# :51-52
# Environment (gravity is fixed for standard terrestrial sim-to-real; opt in for tilted frames)
gravity_range: tuple[float, float] = (9.5, 10.1)
# :59   (this line was `= True` at 3afe09c1)
randomize_gravity: bool = False
# :211-219
# Randomize mass (scales link inertias proportionally under uniform-density geometry)
```

The mass, friction, damping and motor ranges are unchanged. In `src/learning/imitation/_gail.py` the class at HEAD
is `OfflineAdversarialImitation` and accepts an optional `rollout_fn`; "without environment rollouts" (page `:131`)
now describes the default only.

## Why It Is Wrong

"On main" is a claim about the current branch, and the current branch has the opposite gravity default. The Volume 0
note tells readers to disable something that is already disabled, and it says mass is perturbed independently of
inertia, which is no longer so when the engine exposes link inertias.

Refutation attempt: the page carries a pin, and every number is right at that pin. The error is in the words "on
main" and "(default)", which are not limited to the pin.

## Impact

Limited. A reader setting up training would expect gravity noise that is not applied, or would believe that the
package contradicts the textbook advice on correlated mass and inertia.

## Fix Specification

1. Re-pin `articles/upstreamdrift-learning-analytics.qmd` together with AD-J-01 (shared pin). Change `:96` to
   "applies independent uniform multipliers per family at the pinned commit; the mass multiplier also scales link
   inertias when the engine exposes them".
2. Change the gravity row to "9.5–10.1 m/s², **off by default** (`randomize_gravity=False`); opt in for tilted frames".
3. Lines `:16` and `:131`: name the class `OfflineAdversarialImitation` (alias `GAIL`) and say "by default
   (`rollout_fn=None`) no environment rollouts are used; a `rollout_fn` callback can supply them". Update the
   `_gail.py` line reference to the new pin.
4. `vol0_ch12_machine_learning.qmd:433`: replace the last two statements with "Gravity randomization is off by default
   and must be enabled with `randomize_gravity=True`. Mass and inertia are scaled together when the engine exposes
   link inertias; friction, damping and motor gains remain independent." Name the commit instead of "main".
5. `humanoid_envs.py`, `configs.py` and `value_iteration.py` also changed after the pin. Re-check each line citation
   on the page. The 0.3 m and 0.8 thresholds and the hazard cost `2+V` still held at HEAD.
6. Update `PIN` and the line anchors in `tests/test_upstreamdrift_learning_analytics.py`; regenerate claim-audit evidence.

## Tests to Add

- `tests/test_upstreamdrift_learning_analytics.py::test_gravity_default_matches_pin` — assert the page contains
  `randomize_gravity=False` and that neither page contains `randomize_gravity=True` followed by `(default)`.
- The "no current-main phrases" test from AD-J-01 also covers `:96`.

## Acceptance Criteria

- [ ] Both pages state that gravity randomization is off by default at a named commit.
- [ ] Neither page uses "on main" for a default value.
- [ ] The updated learning-analytics tests pass at the new pin.

## Size and Dependencies

S (< 40 changed lines). Do together with AD-J-01.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
