# AD-M-12: State That an In-Polygon ZMP Flag Is Not a Contact-Feasibility Certificate

| Field                    | Value                                                                 |
| ------------------------ | --------------------------------------------------------------------- |
| Audit ID                 | `AD-M-12`                                                             |
| Severity                 | Medium                                                                |
| Category                 | docs-vs-code                                                          |
| Auditor Confidence       | Confirmed-By-Reading                                                  |
| Independent Verification | Not independently re-verified                                         |
| Domain                   | [AD-M](../domains/AD-M.md) — Findings Still Open From Earlier Reviews |
| Suggested Issue Template | Bug report                                                            |
| Suggested Labels         | `bug`                                                                 |
| Size                     | S                                                                     |
| Suggested Assignee       | Low-level agent                                                       |
| Wave                     | 2                                                                     |
| Depends On               | None                                                                  |
| Related                  | None                                                                  |
| Shares Files With        | `AD-J-11`, `AD-L-06`                                                  |
| Owner Decision Needed    | No                                                                    |
| Prior Coverage           | BIO-06 (still present; no caveat added)                               |
| Baseline Commit          | `d3e1c0dd8822`                                                        |

## Locations

- `articles/upstreamdrift-humanoid-balance.qmd` (lines 40)

## Problem

The page documents the `is_valid` flag as polygon membership plus supplied acceleration and never says the flag
can be true while the implied ground reaction is physically impossible (negative total normal force), nor that
friction and per-contact wrench limits are not checked.

## Evidence

`grep -n -i "unilateral\|negative normal\|friction" articles/upstreamdrift-humanoid-balance.qmd` finds no caveat in
lines 29-59. Current UpstreamDrift `zmp_computer.py:192`: `if abs(denom) < 1e-6:` and
`total_normal_force=robot_mass * denom`.

## Why It Is Wrong

ZMP/CoP equivalence and "balance" interpretation require unilateral contact (F_n ≥ 0), friction-cone
feasibility and coplanar support (Vukobratović and Borovac 2004, "Zero-moment point — thirty five years of its
life", Int. J. Humanoid Robotics 1(1)). With centre-of-mass acceleration (0, 0, −2g) the computed ZMP is at the
origin and inside any polygon containing it, while the required normal force is −m·g.

## Impact

A reader takes `is_valid = True` as "the robot is balanced". The page already disclaims hardware certification,
so this is a missing precondition, not a runtime failure.

## Fix Specification

1. After the `is_valid` description (line 40) add a callout: the flag is an implementation check; physical interpretation additionally requires total normal force > 0, tangential force within the friction cone, coplanar support, and no unmodelled external wrench; supplied acceleration can itself be wrong.
2. In the denominator discussion (lines 44-56) add the counterexample in one sentence with numbers (a_z = −2g → F_n = −m g, ZMP at the origin).
3. Open an UpstreamDrift issue proposing `denom <= eps` (reject non-positive support) instead of `abs(denom) < eps`; link it from the callout. Do not describe the upstream code as fixed.

## Tests to Add

- `tests/test_upstreamdrift_humanoid_balance_page.py::test_zmp_validity_caveat_present` (`content_lint`): the page contains "normal force" and "friction" within the ZMP section and the phrase "not a contact-feasibility certificate" (or the exact wording chosen).

## Acceptance Criteria

- [ ] The page lists the unilateral, friction and coplanarity preconditions next to `is_valid`.
- [ ] The −2g counterexample is stated.
- [ ] An UpstreamDrift issue exists and is linked.

## Size and Dependencies

S. Cross-repository follow-up in UpstreamDrift.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
