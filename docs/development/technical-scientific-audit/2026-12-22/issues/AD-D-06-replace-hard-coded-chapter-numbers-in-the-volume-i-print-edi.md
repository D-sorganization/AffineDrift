# AD-D-06: Replace Hard-Coded Chapter Numbers in the Volume I Print Edition

| Field                    | Value                                                                 |
| ------------------------ | --------------------------------------------------------------------- |
| Audit ID                 | `AD-D-06`                                                             |
| Severity                 | Low                                                                   |
| Category                 | docs-vs-code                                                          |
| Auditor Confidence       | Confirmed-By-Reading                                                  |
| Independent Verification | Not independently re-verified                                         |
| Domain                   | [AD-D](../domains/AD-D.md) — "The Geometry of Motion", Volumes I to V |
| Suggested Issue Template | Bug report                                                            |
| Suggested Labels         | `bug`                                                                 |
| Size                     | S                                                                     |
| Suggested Assignee       | Low-level agent                                                       |
| Wave                     | 3                                                                     |
| Depends On               | None                                                                  |
| Related                  | `AD-C-03`, `AD-D-03`                                                  |
| Shares Files With        | `AD-C-03`, `AD-C-04`, `AD-D-02`, `AD-D-03`                            |
| Owner Decision Needed    | No                                                                    |
| Prior Coverage           | New. AD-E-04 is the same class of defect in The Physics of Golf.      |
| Baseline Commit          | `d3e1c0dd8822`                                                        |

## Locations

- `articles/The_Geometry_of_Motion/Volume_I/chapters/ch02_variational.tex` (lines 363)
- `articles/The_Geometry_of_Motion/Volume_I/chapters/ch03_superposition.tex` (lines 233, 368)
- `articles/The_Geometry_of_Motion/Volume_I/chapters/ch03b_induced_acceleration_biomechanics.tex` (lines 154)
- `articles/The_Geometry_of_Motion/Volume_I/chapters/ch04_contraction.tex` (lines 8)
- `articles/The_Geometry_of_Motion/Volume_I/chapters/ch05_optimal_control.tex` (lines 25)
- `articles/The_Geometry_of_Motion/Volume_I/chapters/ch07_counterfactuals.tex` (lines 157)
- `articles/The_Geometry_of_Motion/Volume_I/chapters/ch08_applications.tex` (lines 163)
- `articles/The_Geometry_of_Motion/Volume_I/main.tex` (lines 278-287, 296-345)
- `articles/The_Geometry_of_Motion/nomenclature.tex` (lines 111)

## Problem

`main.tex` includes the file `ch03b_…` as a full chapter, so LaTeX numbers it Chapter 4 and every later chapter is one higher than its file name. Several notation notes cite chapters by file number.

## Evidence

The committed PDF's table of contents reads: 4 Induced Acceleration Analysis, 5 Contraction Theory, 6 Local Optimal Control, 7 Stability–Optimality Duality, 8 Forward Dynamics, Counterfactuals, and Drift, 9 Applications, 10 Parallel Mechanisms. No `\setcounter{chapter}` changes this.

| Source line                    | Printed text                                | Intended chapter     | Print number |
| ------------------------------ | ------------------------------------------- | -------------------- | ------------ |
| `ch03_superposition.tex:233`   | "the velocity projector $P_v$ of Chapter~9" | Parallel Mechanisms  | 10           |
| `ch03_superposition.tex:233`   | "(Chapter~3b)"                              | Induced Acceleration | 4            |
| `ch03b_…tex:154`               | "and Chapter~9"                             | Parallel Mechanisms  | 10           |
| `ch05_optimal_control.tex:25`  | "Chapter~6 writes $u=-Kx$"                  | Duality              | 7            |
| `ch07_counterfactuals.tex:157` | "same symbols as Chapter~9"                 | Parallel Mechanisms  | 10           |
| `ch08_applications.tex:163`    | "see Chapter~7 definition"                  | Counterfactuals      | 8            |

None of these sentences is in the text of the committed PDF, so the wrong numbers will first appear at the next rebuild. References to Chapters 1, 2 and 3 are right. The hard-coded numbers in Volumes II to V were checked and are right.

Four of these notes also send the reader to "the Notation reference" for `Π_M`, `P_v`, `K_c` or the gain sign (`ch03_superposition.tex:233`, `ch03b_…tex:154`, `ch05_optimal_control.tex:25`, `ch07_counterfactuals.tex:157`). In print, the chapter with that title (`articles/The_Geometry_of_Motion/Volume_I/main.tex:296-345`) lists none of them. The projector and `K_c` are in the front-matter "Nomenclature". The gain sign is in neither.

The header at `nomenclature.tex:111`, "Constrained Dynamics (Chapters 3, 7, 9)", has the same fault. It is printed in all six volumes.

## Why It Is Wrong

The clearest case is `ch05_optimal_control.tex:25`. It is itself Chapter 6 in print. It says that gains "in this chapter" use `A + BK`, whereas "Chapter 6 writes $u=-Kx$". The reader is told that one chapter uses both signs.

## Impact

Sign-convention and notation pointers send print readers to the wrong chapter. The web edition is not affected, because its pages are named by file number.

## Fix Specification

1. Use the existing labels:
   - `ch03_superposition.tex:233`: "Chapter~\ref{ch:parallel-mechanisms}" and "Chapter~\ref{ch:iaa_biomechanics}";
   - `ch03b_…tex:154` and `ch07_counterfactuals.tex:157`: "Chapter~\ref{ch:parallel-mechanisms}";
   - `ch05_optimal_control.tex:25`: "Chapter~\ref{ch:duality}";
   - `ch08_applications.tex:163`: "Definition in Section~\ref{def:ch7:DCR}" (the label sits on that subsection).
2. Convert the numbers that are right today as well: `ch02_variational.tex:363`, `ch03_superposition.tex:368`, `ch03b_…tex:161` and `ch04_contraction.tex:8`.
3. `nomenclature.tex:111` is shared by six books and cannot use `\ref`. Name the topics: `\section*{Constrained Dynamics (Volume I: Superposition, Induced Acceleration, Counterfactuals, Parallel Mechanisms)}`. **Coordinate with AD-C-03**, whose step 1 proposes "Volume I, Chapters 3, 3b, 7, 9". Those are file numbers and would be wrong in print.
4. In `ch03_superposition.tex:233`, `ch03b_…tex:154` and `ch07_counterfactuals.tex:157`, change "the Notation reference" to "the Nomenclature". For `ch05_optimal_control.tex:25`, extend the `$\mat{K}_t$` row in the print Notation Reference to "Feedback gain matrix; $u=+Kx$ in Chapter~\ref{ch:optimal-control}, $u=-Kx$ in Chapter~\ref{ch:duality}".
5. `ch05_optimal_control.tex` and `main.tex` are bound evidence paths, so run `python3 -m scripts.regenerate_claim_audit_evidence`. Add a change fragment.

## Tests to Add

- `tests/test_gom_volume1_chapter_refs.py::test_no_hard_coded_chapter_numbers`: no non-comment line in `Volume_I/chapters/*.tex` matches `Chapters?[~ ]\d`.
- In the same file, `test_chapter_refs_resolve`: every `\ref{ch:…}` in Volume I has a matching `\label` in a file that `main.tex` includes.

## Acceptance Criteria

- [ ] The regular expression above finds nothing in Volume I.
- [ ] In a rebuilt PDF, the six references in the table show the numbers in its last column.
- [ ] The nomenclature header names no chapter number.
- [ ] Every "Nomenclature" or "Notation reference" pointer in Volume I leads to a list that contains the symbol.

## Size and Dependencies

S. Must land before the PDF rebuild in AD-D-03. Merge step 3 with AD-C-03.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
