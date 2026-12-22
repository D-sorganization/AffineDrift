# AD-F-07: Add the Y-Up Frame Warning to the Ch28 LaTeX Twin

| Field                    | Value                                                                                                             |
| ------------------------ | ----------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-F-07`                                                                                                         |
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
| Depends On               | `AD-F-03`                                                                                                         |
| Related                  | None                                                                                                              |
| Shares Files With        | `AD-F-02`, `AD-F-03`                                                                                              |
| Owner Decision Needed    | No                                                                                                                |
| Prior Coverage           | None.                                                                                                             |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                    |

## Locations

- `articles/The_Physics_of_Golf/chapters/ch28_impact_collision.tex` (lines 190)
- `articles/The_Physics_of_Golf/quarto/ch28_impact_collision.qmd` (lines 213-220, 214-219)

## Problem

The qmd warns that the spin-loft section departs from the book's default frame; the PDF edition does not.

## Evidence

`ch28_impact_collision.qmd:214–219`:

```
## Y-Up Target Frame (Departure From Site Default)

This section uses a **forward/up/right** frame ($x$ target, $y$ up, $z$ right).
It is not the site default Z-up frame ($x$ target, $y$ left, $z$ up). Apply the
permutation in [Coordinate Frame Conventions](…)
before comparing these angles with launch-monitor tables or UpstreamDrift exports.
```

`ch28_impact_collision.tex:190` has only "Use a forward/up/right frame, face azimuth $\phi$, path azimuth $\psi$, …". A grep for `Y-up`, `Z-up`, `site default` in the tex file returns nothing.

## Why It Is Wrong

ch31 in the same PDF uses Z-up with left-positive azimuth. Without the warning, a PDF reader who carries a face-to-path sign from ch28 into ch31 flips the lateral axis.

## Impact

Sign errors when combining ch28 spin-axis results with ch31 launch geometry from the PDF. The tex does declare its frame, so this is a missing caution, not a wrong statement.

## Fix Specification

Insert before `ch28_impact_collision.tex:190`:

```
\begin{remark}[Y-Up Target Frame]
This section uses a forward/up/right frame ($x$ target, $y$ up, $z$ right). Chapter~31 uses the Z-up frame ($x$ target, $y$ left, $z$ up). Convert with $(x,y,z)_{\text{Z-up}}=(x,-z,y)_{\text{Y-up}}$ before comparing azimuth or spin-axis signs across the two chapters.
\end{remark}
```

Use whichever note/remark environment the book class already defines. Reuse the permutation wording adopted in AD-F-03.

## Tests to Add

- A twin-parity assertion that both editions of ch28 contain the string `Z-up` in the spin-loft section.

## Acceptance Criteria

- [ ] The PDF edition of ch28 states that its frame differs from ch31's and gives the permutation.
- [ ] Display-equation parity for ch28 is unchanged.

## Size and Dependencies

S. Should follow AD-F-03 so the permutation text is identical.

---

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
