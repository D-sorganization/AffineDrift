# AD-F-06: Update the Ch32 UpstreamDrift Bridge That Describes a Retired Putting Simulator

| Field                    | Value                                                                                                             |
| ------------------------ | ----------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-F-06`                                                                                                         |
| Severity                 | Low                                                                                                               |
| Category                 | docs-vs-code                                                                                                      |
| Auditor Confidence       | Confirmed-By-Reading                                                                                              |
| Independent Verification | Not independently re-verified                                                                                     |
| Domain                   | [AD-F](../domains/AD-F.md) — "The Physics of Golf" Chapters 19–End, Glossary, and the Impact/Ball-Flight Articles |
| Suggested Issue Template | Bug report                                                                                                        |
| Suggested Labels         | `bug`                                                                                                             |
| Size                     | S                                                                                                                 |
| Suggested Assignee       | Low-level agent                                                                                                   |
| Wave                     | 3                                                                                                                 |
| Depends On               | None                                                                                                              |
| Related                  | None                                                                                                              |
| Shares Files With        | `AD-D-01`                                                                                                         |
| Owner Decision Needed    | No                                                                                                                |
| Prior Coverage           | None.                                                                                                             |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                    |

## Locations

- `articles/_includes/upstream-implementation/pog-ch32.qmd` (lines 4, 4-10, 7)
- `articles/green-simulation.qmd` (lines 205-212)
- `articles/putting-roll-models.qmd` (lines 238)
- `data/companion/upstream_implementation_links.json` (lines 388-398)
- `tests/test_pog_upstream_bridge_5601.py`

## Problem

The bridge included in ch32 describes, in the present tense, a putting engine and a two-roll-model rule that UpstreamDrift has since retired.

## Evidence

`pog-ch32.qmd:4`: "UpstreamDrift's putting-green engine implements the same stroke, impact and green stages, pinned at commit `27b6eead`."

`pog-ch32.qmd:7`: "`BallRollPhysics` tracks a `BallState` … It requires an explicit roll-model name (`require_roll_model`) because ADR-0045 preserves two putting roll models."

At UpstreamDrift HEAD `06eb3654…`, `src/engines/physics_engines/putting_green/python/` contains only `__init__.py`, `_surface_*.py`, `green_surface.py`, `shared_engine.py`, `turf_properties.py`. `ball_roll_physics.py`, `putter_stroke.py` and `_sim_core.py` are gone. `docs/adr/0058-one-shared-putting-core.md:6, 32–34`: "supersedes decision 4 of ADR-0045" and "**One roll model is active: `usga-stimp-roll/1`.** `ud-legacy-roll/1` is retired."

The site's other putting pages already describe the current code (`articles/putting-roll-models.qmd:238` and `articles/green-simulation.qmd:205–212` describe `putting_dynamics`), so the site contradicts itself.

Attempt to refute: the links are commit-pinned, so they may still resolve; I could not inspect that commit. The defect is the present-tense description and the ADR-0045 rationale, not link rot.

## Why It Is Wrong

The described classes and the two-model rule no longer exist on the upstream default branch; the active implementation is `src/shared/python/putting_dynamics/` (`solver.py:202` `_roll_g = 5.0/7.0`; `friction.py:105` `STIMP_RELEASE_SPEED_MPS = 1.83`).

## Impact

Readers are pointed at a superseded simulator and told that a choice of roll model is required. A second registry entry, `gom-ch02-variational` (`upstream_implementation_links.json:522–534`), lists the same retired `ball_roll_physics.py` path.

## Fix Specification

1. Re-pin the `pog-ch32-putting` entry (`upstream_implementation_links.json:388–398`) to an UpstreamDrift commit that contains ADR-0058, and replace the three retired paths with `src/shared/python/putting_dynamics/solver.py`, `friction.py`, `stimpmeter.py`, `turf.py` (keep `green_surface.py` and `turf_properties.py` if still present at the new pin).
2. Rewrite `pog-ch32.qmd:4–10` to describe the shared core: roll law `(5/7) g` on the slope gradient in pure roll, full `−g∇h` in skid; Stimpmeter release speed 1.83 m/s; chord-limited capture bound `capture_speed_mps` (~1.64 m/s at the centre) and its stated difference from the chapter's finite-ball derivation; one active roll model `usga-stimp-roll/1` per ADR-0058.
3. Remove `ball_roll_physics.py` from the `gom-ch02-variational` paths at `:533` or re-pin that entry as well.
4. Run `python3 scripts/check_upstream_implementation_links.py` and the `tests/test_pog_upstream_bridge_5601.py` family.

## Tests to Add

- Extend `scripts/check_upstream_implementation_links.py` (or its test) so that, when a sibling UpstreamDrift checkout is available, each registry path is reported if it is absent at that checkout's HEAD (warning level, since pins are intentionally historical).

## Acceptance Criteria

- [ ] `pog-ch32.qmd` names only modules that exist at its pinned commit and does not cite ADR-0045's two-model rule as current.
- [ ] The bridge and `putting-roll-models.qmd` §5.1 describe the same upstream implementation.
- [ ] Link-registry check passes.

## Size and Dependencies

S–M. Needs network access to choose and verify the new pin.

---

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
