# AD-E-04: Replace Hard-Coded Chapter Numbers and Regenerate the Web Table of Contents

| Field                    | Value                                                             |
| ------------------------ | ----------------------------------------------------------------- |
| Audit ID                 | `AD-E-04`                                                         |
| Severity                 | Medium                                                            |
| Category                 | docs-vs-code                                                      |
| Auditor Confidence       | Confirmed-Reproduced                                              |
| Independent Verification | Not independently re-verified                                     |
| Domain                   | [AD-E](../domains/AD-E.md) — "The Physics of Golf", Chapters 1–18 |
| Suggested Issue Template | Bug report                                                        |
| Suggested Labels         | `bug`                                                             |
| Size                     | S                                                                 |
| Suggested Assignee       | Low-level agent                                                   |
| Wave                     | 2                                                                 |
| Depends On               | None                                                              |
| Related                  | `AD-E-01`                                                         |
| Shares Files With        | `AD-H-08`, `AD-M-42`                                              |
| Owner Decision Needed    | No                                                                |
| Prior Coverage           | none                                                              |
| Baseline Commit          | `d3e1c0dd8822`                                                    |

## Locations

- `articles/The_Physics_of_Golf/chapters/ch04_forces_and_torques.tex` (lines 189)
- `articles/The_Physics_of_Golf/chapters/ch21_spine_modeling.tex`
- `articles/The_Physics_of_Golf/chapters/ch24_motor_control_brain.tex`
- `articles/The_Physics_of_Golf/quarto/ch04_forces_and_torques.qmd` (lines 282)
- `index.qmd`

## Problem

The book's chapter order was rearranged into ten parts (in `main.tex` and in `quarto/_quarto.yml`), so chapters are no longer numbered by their file names in any automatically numbered rendering. Two sentences in Chapter 4 still cite "Chapter 24" by number, and the hand-written table of contents on the web index page still lists three parts, numbers chapters by file name, and carries three chapter titles in this slice that were changed in the chapters themselves.

## Evidence

- `main.tex:321–381` includes chapters in the order ch01–03 | 04–06 | 07, 08, 09, 09b | 10, 15, 16, 17, 19, 29, 28, 31, 32 | 18 | 11, 12, 20 | 21, 22, 23 | 30, 30b | 24, 25, 26, 27 | 13, 14, with no `\setcounter{chapter}`. `quarto/_quarto.yml` lists the same order under `type: book` with `number-sections: true`.
- The committed PDF's table of contents (`../evidence/AD-E/toc.txt`) numbers them sequentially: 10 Passive Stabilization, 11 Energy Transfer, 12 Ground-Reaction Forces, …, 20 Inverse Dynamics, 21 Flexible Shaft, 22 Fascia, 23 Soft Tissue, **24 Modeling the Spine**, …, **29 Motor Control I**.
- `chapters/ch04_forces_and_torques.tex:189`: "Chapter 24 develops the relation to observation and motor control." Line 334: "…Chapter 7 develops compatible motion and reaction power, and Chapter 24 adds the observation and actuation states needed for motor control." Both sentences are in the PDF text (`full.txt` lines 7472 and 7844). In the PDF, Chapter 24 is the spine chapter (`chapters/ch21_spine_modeling.tex`, label `ch:spine_modeling`); the intended target is `chapters/ch24_motor_control_brain.tex`, label `ch:motor_control_brain`.
- Every other cross-chapter reference in the tex twins of this slice already uses `Chapter~\ref{…}` (19 instances found by grep), so these two are the only wrong ones; the plain numbers 2, 3, 5 and 7 elsewhere happen to be unaffected by the reordering.
- `quarto/index.qmd:74,92,104` list "Part I: Foundations & Multibody Models", "Part II: Musculoskeletal & Multibody Dynamics", "Part III: Motor Control, Impact & Execution".
- Stale titles in `quarto/index.qmd` versus the chapter H1 and `pagetitle`:
  - line 82 "Chapter 7: Constraint Forces: The Hidden Engines of the Swing" — the chapter is titled "Constraint Forces: Coupling, Work and Control";
  - line 83 "Chapter 8: The Triple Pendulum: Adding the Wrists" — the chapter is titled "The Triple Pendulum: Coupling, Release and Control";
  - line 88 "Chapter 12: Fascia and Connective Tissue: Separating Myth From Mechanics" — the chapter is titled "…Material Mechanics and Evidence".
    Outside this slice the same list also disagrees with the PDF titles for Chapters 19, 21 and 26.

## Why It Is Wrong

In the PDF the reader is sent to the spine chapter for "observation and motor control". The two stale titles in this slice also misstate the physics of the chapters they name: Chapter 7's own text establishes that ideal stationary constraints do no net work, so "hidden engines" contradicts the chapter; Chapter 8's third link (`ch08_triple_pendulum.qmd:44`: upper arm, forearm-and-hand aggregate, club) adds the elbow, while the wrist hinge is already the second joint of Chapter 3's two-link model, so "adding the wrists" is incorrect. The web index and the book configuration next to it describe two different part structures for the same book.

## Impact

Wrong cross-reference in the PDF; a web table of contents that advertises claims the chapters were rewritten to remove; "Chapter N" means different chapters on the index page and in any numbered rendering for every chapter after 9.

## Fix Specification

1. `chapters/ch04_forces_and_torques.tex:189`: "Chapter~\ref{ch:motor_control_brain} develops the relation to observation and motor control."
   Line 334: "…Chapter~\ref{ch:constraint_forces} develops compatible motion and reaction power, and Chapter~\ref{ch:motor_control_brain} adds the observation and actuation states needed for motor control." Convert the remaining plain "Chapter 3/5/7" references in that file to `\ref` as well (labels `ch:03_double_pendulum`, `ch:05_affine_structure`, `ch:constraint_forces`).
2. `quarto/ch04_forces_and_torques.qmd:282,484`: replace "Chapter 24" by a titled link, `[Motor Control I: The Brain as Controller](ch24_motor_control_brain.html)`, so the sentence does not depend on numbering.
3. `quarto/index.qmd:72–116`: regenerate the table of contents from `quarto/_quarto.yml` (part names and order) and each chapter's H1 title. Either drop the "Chapter N:" prefixes or number sequentially in book order; do not number by file name. Implement as `scripts/build_pog_index_toc.py` with a `--check` mode, writing between two marker comments in `index.qmd`.
4. State the numbering policy once in `index.qmd` ("chapter numbers follow reading order; file names keep their historical numbers").

## Tests to Add

- `tests/test_pog_front_matter.py::test_index_titles_match_chapter_h1` — every link in the index table of contents has link text ending with the target file's H1 title.
- `tests/test_pog_front_matter.py::test_index_order_matches_book_config` — the linked files appear in the order and under the part names given in `quarto/_quarto.yml`.
- `tests/test_pog_front_matter.py::test_no_hardcoded_chapter_numbers_in_tex` — no file in `articles/The_Physics_of_Golf/chapters/` matches `Chapters? \d+` outside comments.
- `tests/test_pog_front_matter.py::test_tex_include_order_matches_book_config` — the `\include` order in `main.tex` equals the chapter order in `quarto/_quarto.yml`.

## Acceptance Criteria

- [ ] In the rebuilt PDF the two Chapter 4 sentences resolve to "Motor Control I: The Brain as Controller".
- [ ] `grep -nE "Chapters? [0-9]+" articles/The_Physics_of_Golf/chapters/ch*.tex` returns only comment lines.
- [ ] The index page lists ten parts in the same order as `quarto/_quarto.yml`, and no link text contains "Hidden Engines", "Adding the Wrists" or "Separating Myth".
- [ ] `python3 scripts/build_pog_index_toc.py --check` passes, and `python3 scripts/check_title_case.py` passes.

## Size and Dependencies

S–M (two tex lines, two qmd lines, one generated block, a generator script of about 80 lines, four tests). Item 3 touches chapters outside this slice (titles for ch19–ch32); coordinate with the owners of those slices. Must precede the PDF rebuild in AD-E-01.

## Reproduction Scripts

- [`toc.txt`](../evidence/AD-E/toc.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
