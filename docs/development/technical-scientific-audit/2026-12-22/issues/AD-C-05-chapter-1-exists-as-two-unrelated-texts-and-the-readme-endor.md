# AD-C-05: Chapter 1 Exists as Two Unrelated Texts, and the README Endorses a Converter That Would Overwrite the Web Chapters

| Field                    | Value                                                                                                  |
| ------------------------ | ------------------------------------------------------------------------------------------------------ |
| Audit ID                 | `AD-C-05`                                                                                              |
| Severity                 | Medium                                                                                                 |
| Category                 | docs-vs-code                                                                                           |
| Auditor Confidence       | Confirmed-Reproduced                                                                                   |
| Independent Verification | Not independently re-verified                                                                          |
| Domain                   | [AD-C](../domains/AD-C.md) — The Geometry of Motion, Volume 0: Mathematical and Mechanical Foundations |
| Suggested Issue Template | Bug report                                                                                             |
| Suggested Labels         | `bug`                                                                                                  |
| Size                     | M                                                                                                      |
| Suggested Assignee       | Owner decision first, then low-level agent                                                             |
| Wave                     | 2                                                                                                      |
| Depends On               | None                                                                                                   |
| Related                  | `AD-C-01`, `AD-C-06`                                                                                   |
| Shares Files With        | None                                                                                                   |
| Owner Decision Needed    | Yes — see Fix Specification                                                                            |
| Prior Coverage           | Related to the prior review's stated limit (`supplemental-gom-completion.md:27`: LaTeX                 |
| Baseline Commit          | `d3e1c0dd8822`                                                                                         |

## Locations

- `AGENTS.md`
- `README.md` (lines 10-11, 34-45, 40-43, 9-11)
- `articles/The_Geometry_of_Motion/README.md` (lines 36-43)
- `articles/The_Geometry_of_Motion/Volume_0/chapters/ch01_linear_algebra.tex`
- `articles/The_Geometry_of_Motion/quarto/convert_tex_to_qmd.py` (lines 113-124)
- `articles/The_Geometry_of_Motion/quarto/volume0.qmd`
- `config/tree-parity-baseline.json`
- `scripts/check_tree_parity.py` (lines 4-7)
- `tests/test_linear_algebra_rigor.py`
- `tests/test_script_output_contracts.py` (lines 232)

## Problem

The README says the web chapters are derived mirrors of the LaTeX, that LaTeX wins when they differ, and that a
script can regenerate the web chapters. None of that describes Volume 0 today. Chapter 1's two editions share
about a tenth of their words. Corrections have landed on the web only (AD-C-01, AD-C-06). The script's `main()`
would overwrite all twelve hand-maintained web chapters and the volume overview page.

## Evidence

`README.md:40-43`:

> | **LaTeX** (`.tex`) | `Volume_I/chapters/`, `Volume_II/`, etc. | Print/PDF typesetting | **Yes** — primary source |
> | **Quarto** (`.qmd`) | `quarto/` | Website rendering | Derived/mirror |
>
> The `.qmd` files in `quarto/` are website-adapted versions of the LaTeX chapters. When content differs, the LaTeX
> source is authoritative. A `convert_tex_to_qmd.py` script in `quarto/` can help regenerate the Quarto versions

Contradicted by `AGENTS.md` ("Author in `.qmd`") and by `scripts/check_tree_parity.py:4-7`:

> `articles/*/quarto/` produces the website. They are maintained by hand, and
> nothing has been checking that they agree.

Word-level comparison (`../evidence/AD-C/prosediff.py.txt`, markup stripped):

| Chapter    | Web tokens | Print tokens |               Similarity |
| ---------- | ---------: | -----------: | -----------------------: |
| 1          |      3,643 |       11,465 |                   0.0995 |
| 4          |      7,928 |        6,990 | 0.9106 (inlined listing) |
| 2, 3, 5–12 |          — |            — |            0.9709–0.9947 |

Chapter 1 sections present in only one edition:

- Web only: "Stable Systems Can Amplify Perturbations" (`:201`), "Manipulability Requires a Declared Budget"
  (`:245`), "Mechanical Matrices and Their Transformations" (`:284`), Examples 1.1–1.3 (`:314-327`).
- Print only: "Historical Context" (`:25`), "The Axioms of a Vector Space" (`:88`), "The Spectral Theorem for
  Symmetric Matrices" (`:512`), "Truncated SVD and Low-Rank Approximation" (`:704`), "Dyads, Dyadics, and Tensor
  Products" (`:764`), "Matrix Decompositions for Computation" (`:1095`).

`convert_tex_to_qmd.py:113-124` writes `quarto/vol0_<chapter>.qmd` for every `.tex` in `Volume_0/chapters` and
then rewrites `volume0.qmd` as a list of include directives. Lines 127–138 write Volume I and II pages with
titles that no longer match the canonical titles in `README.md:10-11`. The only test,
`tests/test_script_output_contracts.py:232`, runs it against a temporary directory.

`scripts/check_tree_parity.py` reports "No new divergences. 2 known"; it checks chapter presence and a curated
list of quantities, not section or statement parity.

## Why It Is Wrong

The documented source-of-truth rule is the opposite of practice and of the agent instructions. Both Chapter 1
texts are mathematically correct, so this is not an error in either edition. It is a process defect: an
implementer following the README would either fix the wrong file or run a converter that reverts the GMB01 fix,
removes the notation and UpstreamDrift includes, and replaces the rewritten Chapter 1.

## Impact

Website and PDF readers of Chapter 1 read different books. Every future correction has two candidate files and
no gate that says both were changed. The converter is one command away from destroying the web edition's
corrections; the Chapter 10 contract test would catch only that one chapter.

## Fix Specification

1. Decide which Chapter 1 text is the book. Recommended: keep both bodies of material, because each has content
   the other lacks and both pass `tests/test_linear_algebra_rigor.py`. Port the four web-only sections into
   `ch01_linear_algebra.tex` (after the print "What the Pseudoinverse Does Not Guarantee" subsection at `:1071`),
   and port the six print-only sections into the `.qmd` in print order. This needs an owner decision; see Open
   Questions.
2. Rewrite `README.md:34-45` and `:55` to say: both trees are hand-maintained sources; every content change must
   be made in both; neither is regenerated from the other; `scripts/check_tree_parity.py` is the gate.
3. Make the converter safe. In `convert_tex_to_qmd.py`, give `main()` a required `--output-dir` argument, and
   make it refuse (raise `SystemExit` with a clear message) when the output directory is the tracked
   `articles/The_Geometry_of_Motion/quarto` directory. Update the stale titles at lines 127–138 to the canonical
   ones in `README.md:9-11`, or delete the Volume I/II index writers.
4. Extend `scripts/check_tree_parity.py` with a third divergence class, "section coverage": for each Geometry of
   Motion Volume 0 chapter pair, extract `##`/`###` headings from the `.qmd` and `\section`/`\subsection` titles
   from the `.tex`, normalise case and punctuation, and report headings present in one tree only. Record today's
   differences in `config/tree-parity-baseline.json` so the gate ratchets.
5. Add a change fragment; run `python3 -m scripts.regenerate_claim_audit_evidence` if the chapter files change.

## Tests to Add

- `tests/test_check_tree_parity.py`: a fixture pair with one heading missing on each side; assert both are
  reported and that a baseline entry suppresses them.
- `tests/test_script_output_contracts.py`: assert `main()` exits non-zero when pointed at the tracked `quarto`
  directory, and still succeeds for a temporary directory.

## Acceptance Criteria

- [ ] `README.md` no longer calls the Quarto tree derived or the LaTeX tree authoritative.
- [ ] Running the converter without an explicit output directory cannot modify tracked `.qmd` files.
- [ ] `check_tree_parity.py` reports section-level differences and the Chapter 1 differences are either resolved
      or baselined against a tracked issue.

## Size and Dependencies

M for steps 2–4; L if Chapter 1 is fully reconciled (step 1). Step 4 would have caught the print lag in AD-C-01
and AD-C-06.

## Reproduction Scripts

- [`prosediff.py.txt`](../evidence/AD-C/prosediff.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
