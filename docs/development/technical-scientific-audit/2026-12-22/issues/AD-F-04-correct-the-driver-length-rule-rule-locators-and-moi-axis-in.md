# AD-F-04: Correct the Driver-Length Rule, Rule Locators, and MOI Axis in the Canonical Parameter Registry

| Field                    | Value                                                                                                             |
| ------------------------ | ----------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-F-04`                                                                                                         |
| Severity                 | Low                                                                                                               |
| Category                 | citation                                                                                                          |
| Auditor Confidence       | Confirmed-By-Reading                                                                                              |
| Independent Verification | Not independently re-verified                                                                                     |
| Domain                   | [AD-F](../domains/AD-F.md) — "The Physics of Golf" Chapters 19–End, Glossary, and the Impact/Ball-Flight Articles |
| Suggested Issue Template | correction                                                                                                        |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                        |
| Size                     | S                                                                                                                 |
| Suggested Assignee       | Low-level agent                                                                                                   |
| Wave                     | 3                                                                                                                 |
| Depends On               | None                                                                                                              |
| Related                  | None                                                                                                              |
| Shares Files With        | `AD-M-11`                                                                                                         |
| Owner Decision Needed    | No                                                                                                                |
| Prior Coverage           | None.                                                                                                             |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                    |

## Locations

- `PARAMETERS.md` (lines 15, 16, 5, 5-6)
- `articles/The_Physics_of_Golf/chapters/ch28_impact_collision.tex` (lines 131)
- `data/canonical_parameters.json` (lines 14)
- `scripts/check_parameters.py`

## Problem

The generated parameter table presents 46 in as the regulation maximum driver length and cites rule numbers that do not locate the stated limits. The driver-MOI definition names a different axis from the one the chapter and the governing-body limit use.

## Evidence

`PARAMETERS.md:16`:

```
| Driver length (regulation maximum) | $L$ | m | Maximum allowed driver length (46 in) converted to metres. | 1.1684 | USGA Rule 1-1c; UpstreamDrift DRIVER_LENGTH_MAX_M | USGA/R&A Equipment Rules | PoG ch02, PoG ch11 (flexible shaft) | …
```

`PARAMETERS.md:5–6`: "Equipment Rules, Rule 5-1 (mass not greater than 1.620 oz / 45.93 g)" and "Equipment Rules, Rule 5-2 (diameter not less than 1.680 in / 42.67 mm)".

`PARAMETERS.md:15`: "Typical moment of inertia of a driver head about its center of gravity, perpendicular to the face. | 4.5×10⁻⁴". ch28 uses the same value as "yaw inertia $I_{zz}$" about the vertical axis (`chapters/ch28_impact_collision.tex:131`).

Upstream: `physics_constants.py:141–143` `DRIVER_LENGTH_MAX_M = PhysicalConstant(1.1684, "m", "USGA Rule 1-1c", "Max driver length (46 inches)")`.

## Why It Is Wrong

- The Equipment Rules limit on club length (Part 2, Section 1c) is 48 in (1.2192 m) for clubs other than putters. The 46 in limit exists only as optional Model Local Rule G-10, available from 1 January 2022 for professional and elite amateur competitions. Sources: USGA "Local Rule: USGA, R&A limit club length" (usga.org, October 2021); R&A "New MLR option for club length" (randa.org).
- The numerical ball limits (45.93 g, 42.67 mm) are right, but they sit in Equipment Rules Part 4 (Weight; Size), formerly Appendix III. "Rule 5-1 / 5-2" are not the locations of those limits, and "Rule 1-1c" is not a rule number in either the pre-2019 Rules or the Equipment Rules.
- The USGA/R&A clubhead MOI limit (5900 g·cm², test tolerance 100 g·cm²) is defined about the vertical axis through the centre of gravity (USGA "Notice: Clubhead inertia test and limit"; test protocol TPX3005). "Perpendicular to the face" names a horizontal axis.

## Impact

Values used in this slice are unaffected (ch28 uses 4.5×10⁻⁴ kg m² as a yaw inertia, which is typical and below the 5.9×10⁻⁴ limit). The risk is that PoG ch02 and ch11, which the registry lists as consumers, present 46 in as the Rules limit, and that readers cannot find the cited rules. Those chapters are outside this slice; the coordinator should cross-check with the ch01–ch18 auditors.

## Fix Specification

Edit `data/canonical_parameters.json` (the source), then regenerate `PARAMETERS.md` with the repo's generator (`scripts/check_parameters.py`):

1. Driver length entry (`shaft_length_driver`, `:300–309`): name → "Driver length (Model Local Rule G-10 limit)"; definition → "46 in limit on clubs other than putters under optional Model Local Rule G-10 (from 1 January 2022). The Equipment Rules limit (Part 2, Section 1c) is 48 in (1.2192 m)."; source → "R&A/USGA Equipment Rules, Part 2, Section 1c (48 in); Model Local Rule G-10 (46 in); UpstreamDrift DRIVER_LENGTH_MAX_M". Keep the value 1.1684.
2. Ball mass (`:14`) source → "R&A/USGA Equipment Rules, Part 4 (Weight): not greater than 1.620 oz / 45.93 g". Ball radius (`:51`) source → "R&A/USGA Equipment Rules, Part 4 (Size): diameter not less than 1.680 in / 42.67 mm". Confirm the section numbers against the current Equipment Rules text before committing.
3. Driver MOI (`:285`) definition → "Typical moment of inertia of a driver head about the vertical axis through its centre of gravity (the axis of the USGA/R&A MOI limit, 5900 g·cm² = 5.9×10⁻⁴ kg·m²)."
4. Open a coordinated UpstreamDrift issue to correct the source and description strings at `physics_constants.py:141–143` (and the "(perpendicular to face)" comment at line 160). Do not rename the constant.

## Tests to Add

- Extend the parameter-registry test to assert that no entry's source matches `Rule 5-1`, `Rule 5-2` or `Rule 1-1c`, and that the driver-length definition mentions both `48 in` and `G-10`.

## Acceptance Criteria

- [ ] `PARAMETERS.md` no longer calls 46 in the regulation maximum without naming Model Local Rule G-10 and the 48 in rule limit.
- [ ] Ball-limit sources cite the Equipment Rules part that contains them.
- [ ] The MOI definition names the vertical axis through the centre of gravity.
- [ ] `python3 scripts/check_parameters.py` (check mode) passes with the regenerated table.

## Size and Dependencies

S in AffineDrift. Cross-repo dependency on UpstreamDrift for item 4.

---

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
