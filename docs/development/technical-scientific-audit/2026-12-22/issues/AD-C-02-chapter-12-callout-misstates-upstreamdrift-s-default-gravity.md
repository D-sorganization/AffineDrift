# AD-C-02: Chapter 12 Callout Misstates UpstreamDrift's Default Gravity Randomisation

| Field                    | Value                                                                                                  |
| ------------------------ | ------------------------------------------------------------------------------------------------------ |
| Audit ID                 | `AD-C-02`                                                                                              |
| Severity                 | Medium                                                                                                 |
| Category                 | docs-vs-code                                                                                           |
| Auditor Confidence       | Confirmed-By-Reading                                                                                   |
| Independent Verification | Not independently re-verified                                                                          |
| Domain                   | [AD-C](../domains/AD-C.md) — The Geometry of Motion, Volume 0: Mathematical and Mechanical Foundations |
| Suggested Issue Template | Bug report                                                                                             |
| Suggested Labels         | `bug`                                                                                                  |
| Size                     | S                                                                                                      |
| Suggested Assignee       | Low-level agent                                                                                        |
| Wave                     | 2                                                                                                      |
| Depends On               | None                                                                                                   |
| Related                  | None                                                                                                   |
| Shares Files With        | `AD-C-06`, `AD-J-07`, `AD-J-11`, `AD-L-06`                                                             |
| Owner Decision Needed    | No                                                                                                     |
| Prior Coverage           | New                                                                                                    |
| Baseline Commit          | `d3e1c0dd8822`                                                                                         |

## Locations

- `articles/The_Geometry_of_Motion/Volume_0/chapters/ch12_machine_learning.tex`
- `articles/The_Geometry_of_Motion/quarto/vol0_ch12_machine_learning.qmd` (lines 432-434, 433)
- `articles/upstreamdrift-learning-analytics.qmd`

## Problem

A boxed note titled "What UpstreamDrift ships by default" says UpstreamDrift randomises gravity magnitude by
default and that this contradicts the chapter's guidance. In the UpstreamDrift tree the default is off. The note
is not pinned to a commit, unlike every other UpstreamDrift reference in Volume 0.

## Evidence

`vol0_ch12_machine_learning.qmd:433`:

> UpstreamDrift's `DomainRandomizationConfig` (`src/learning/sim2real/domain_randomization.py`, audited on main)
> applies **independent** uniform multipliers to mass, friction, damping, and motor gains, and draws **gravity
> magnitude** uniformly in **9.5–10.1 m/s²** when `randomize_gravity=True` (default). That contradicts the
> correlated-parameter guidance above unless you disable gravity randomisation or replace the config.

UpstreamDrift `src/learning/sim2real/domain_randomization.py:51-59` at HEAD
`06eb3654b6e3d92c4af002e5fe4f95a20a7621c1`:

```python
    # Environment (gravity is fixed for standard terrestrial sim-to-real; opt in for tilted frames)
    gravity_range: tuple[float, float] = (9.5, 10.1)

    # Which parameters to randomize
    randomize_mass: bool = True
    randomize_friction: bool = True
    randomize_damping: bool = True
    randomize_motor: bool = True
    randomize_gravity: bool = False
```

UpstreamDrift's own test asserts the same, `tests/robotics/wave6_robotics/test_wbc_issue_15012.py:246`:
`assert cfg.randomize_gravity is False and "gravity" not in applied`.

The same module scales link inertias with the mass multiplier (`:211-219`), which is the "mass and inertia should
vary consistently" behaviour the chapter asks for.

## Why It Is Wrong

The parenthetical "(default)" is false for the code as it stands. The stated remedy, "disable gravity
randomisation", describes the existing default. The range and the independent per-family multipliers are
reported correctly.

I could not date the change: the local UpstreamDrift history is shallow. Either the note was wrong when written
or the default changed afterwards. In both cases the published statement is now false, and "audited on main"
gives a reader no way to tell which revision was audited.

## Impact

The textbook publicly attributes to a sibling project a default it does not have and calls it a contradiction of
good practice. A reader configuring a study is told to turn off something already off, and is not told about the
behaviour that does apply.

## Fix Specification

1. Replace `vol0_ch12_machine_learning.qmd:432-434` with:

   ```markdown
   ::: {.callout-note title="What UpstreamDrift Ships by Default"}
   UpstreamDrift's `DomainRandomizationConfig`
   (`src/learning/sim2real/domain_randomization.py` in UpstreamDrift at commit `06eb3654`,
   pinned commit `06eb3654`) draws one **independent** uniform multiplier per parameter family: mass 0.8–1.2
   (link inertias are scaled by the same factor), friction 0.5–1.5, damping 0.8–1.2, and motor strength and
   actuator gains 0.9–1.1. Gravity randomisation is **off by default** (`randomize_gravity=False`); when enabled
   it draws magnitude uniformly in 9.5–10.1 m/s². The independent per-family multipliers do not represent
   correlated subject parameters, so replace the config when a study needs them. See
   [UpstreamDrift Learning, RL, and Analytics](../../upstreamdrift-learning-analytics.html).
   :::
   ```

   Before committing, confirm the four ranges and the flag at the pinned commit and substitute a newer SHA if the
   implementer verifies a newer one.

2. The print twin has no such note; add nothing to `ch12_machine_learning.tex`.
3. Outside this slice, for the owner of `articles/upstreamdrift-learning-analytics.qmd`: line 104 reads
   "`9.5–10.1 m/s²` with `randomize_gravity=True`" and line 106 says the Volume 0 note reconciles it. Add
   "(default `False`)" to the table row.
4. Run `python3 -m scripts.regenerate_claim_audit_evidence`; add a change fragment.

## Tests to Add

- `tests/test_gom_vol0_ch12_upstream_callout.py`, modelled on `tests/test_gom_vol0_ch02_upstream_bridge_5601.py`:
  assert the chapter contains `randomize_gravity=False`, does not contain "`randomize_gravity=True` (default)",
  and that every `UpstreamDrift/blob/<sha>/` link in the callout uses one 40-character pin.

## Acceptance Criteria

- [ ] The callout states the default as off and names a 40-character commit.
- [ ] The new content test passes; `python3 scripts/check_title_case.py` passes for the callout title.
- [ ] Trust-ledger evidence regenerated.

## Size and Dependencies

S. No dependency.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
