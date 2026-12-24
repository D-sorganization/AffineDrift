# AD-K-03: Cross-Reference Gate Reads 63 of 434 Rendered Documents; Two Unresolved References Exist Outside It

| Field                    | Value                                                                                                                              |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-K-03`                                                                                                                          |
| Severity                 | Medium                                                                                                                             |
| Category                 | validation-gap                                                                                                                     |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                               |
| Independent Verification | Not independently re-verified                                                                                                      |
| Domain                   | [AD-K](../domains/AD-K.md) — Website Implementation: Interactive Simulations, Build, Service Worker, Accessibility, CI and Gates   |
| Suggested Issue Template | Bug report                                                                                                                         |
| Suggested Labels         | `bug`                                                                                                                              |
| Size                     | S                                                                                                                                  |
| Suggested Assignee       | Low-level agent                                                                                                                    |
| Wave                     | 2                                                                                                                                  |
| Depends On               | None                                                                                                                               |
| Related                  | None                                                                                                                               |
| Shares Files With        | `AD-D-03`, `AD-H-08`, `AD-J-06`, `AD-K-01`, `AD-K-02`, `AD-K-05`, `AD-K-08`, `AD-K-09`, `AD-L-02`, `AD-L-04`, `AD-L-08`, `AD-L-09` |
| Owner Decision Needed    | No                                                                                                                                 |
| Prior Coverage           | None.                                                                                                                              |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                     |

## Locations

- `.github/workflows/ci-standard.yml` (lines 211-218)
- `_quarto.yml`
- `articles/affine-nature-golf-swing.qmd` (lines 1226)
- `articles/drifter-manifesto.qmd` (lines 1143)
- `articles/theory-part1.qmd` (lines 295)
- `articles/theory-part4.qmd` (lines 293)
- `critiques/geometric_stiffness_omission.md` (lines 53)
- `scripts/check_quarto_xrefs.py` (lines 34-40)
- `scripts/public-site-evidence.js`
- `scripts/verify-public-site.js`
- `src/tools/check_site_health.py`

## Problem

The CI step "Verify Quarto Cross-References Resolve" scans two book directories and one standalone
manuscript. The website's other rendered documents are never scanned, although the step's own comment
explains that an unresolved `@sec-`/`@eq-` reference does not fail the render and ships as a literal key.
Applying the same scanner to the rest of the render list finds two references whose targets are defined
only in a different document; a Quarto _website_ resolves cross-references per document (cross-document
resolution is a book-project feature), so both print as unresolved keys. The script also exits 0 with "no
Quarto projects found; nothing to check" if the configured directories are missing.

## Evidence

`scripts/check_quarto_xrefs.py:34-40, 144-146`:

```python
BOOKS = (
    Path("articles/The_Physics_of_Golf/quarto"),
    Path("articles/The_Geometry_of_Motion/quarto"),
)

# Standalone Quarto manuscripts outside the book projects (one file each).
STANDALONE = (Path("articles/tangent-hyperplane-articles/Tangent_Hyperplanes_Unified_Thesis.qmd"),)
...
    if not projects:
        print("  no Quarto projects found; nothing to check")
        return 0
```

`articles/theory-part1.qmd:295` (excerpt):

```text
… reverses the sign of centrifugal geometric stiffness (@eq-pendulum_flex_block in [Part 4](theory-part4.html)).
```

`{#eq-pendulum_flex_block}` is defined in `articles/theory-part4.qmd:293`,
`articles/affine-nature-golf-swing.qmd:1226` and `articles/drifter-manifesto.qmd:1143` — not in
`theory-part1.qmd` or anything it includes. Likewise `critiques/geometric_stiffness_omission.md:53` uses
`@eq-eta_planar`, defined only in those three articles.

Reproduction (`../evidence/AD-K/xref_census.py.txt`: the repository's `scan()` on every rendered document plus its
include closure, resolving per document, skipping underscore-prefixed partials and the gated trees):

```text
rendered documents: 434 | files the gate reads: 64 | rendered documents the gate reads: 63
ungated rendered documents that use @sec-/@eq-/@fig-/... references: 16
ungated rendered documents with at least one unresolved reference: 2
total unresolved (file, key) pairs: 2
  articles/theory-part1.qmd: 1 unresolved, e.g. articles/theory-part1.qmd:295 @eq-pendulum_flex_block  keys=['eq-pendulum_flex_block']
  critiques/geometric_stiffness_omission.md: 1 unresolved, e.g. critiques/geometric_stiffness_omission.md:53 @eq-eta_planar  keys=['eq-eta_planar']
```

Refutation attempts: searched `scripts/filters/*.lua` for a filter that resolves cross-page equation
references (none mention `crossref` or `@eq-`); searched `scripts/verify-public-site.js`,
`scripts/public-site-evidence.js`, `src/tools/check_site_health.py` and `tests/e2e` for a rendered-output
check for `?@`/`?sec-` strings (none). A first census that treated underscore-prefixed chapter partials as
standalone documents produced 90 false positives and was discarded.

## Why It Is Wrong

The gate's name and comment present it as protecting the site from a silently wrong output class; it
protects 15 % of the rendered documents. The two live instances sit on the first theory page and on a
published critique, at exactly the sentences that point the reader to the governing equation.

## Impact

Readers of Theory Part 1 see an unresolved reference marker instead of an equation number in the
inextensibility paragraph; the critique page likewise. Any future broken `@`-reference in the 371 ungated
documents (16 of which use such references today) passes CI.

## Fix Specification

1. In `scripts/check_quarto_xrefs.py`, add a third project kind `"website"`: read `project.render` from
   `_quarto.yml` (reuse `scripts.quarto_render_scope.catalog_from_repo(...).rendered`), drop paths under
   `BOOKS`, drop any path with a component starting with `_`, and for each remaining `.qmd`/`.md` build one
   single-document project consisting of the document plus its transitive `{{< include >}}` closure. Resolve
   references against that closure only.
2. Change the empty-project branch to `return 1` with a message naming the missing directories (a moved
   book must not turn the gate off).
3. Fix the two live references by replacing the `@key` with an explicit link, which Quarto resolves on a
   website: in `articles/theory-part1.qmd:295` write
   `([the flexible-pendulum block equation in Part 4](theory-part4.html#eq-pendulum_flex_block))`; in
   `critiques/geometric_stiffness_omission.md:53` write
   `[the planar $\eta$ equation](../articles/theory-part4.html#eq-eta_planar)` (verify the relative path
   against the rendered route of the critique).
4. Run `python3 -m scripts.regenerate_claim_audit_evidence` (both files are likely bound by trust ledgers)
   and `python3 scripts/check_title_case.py`.
5. Do not add an allowlist for unresolved keys.

## Tests to Add

- `tests/test_check_quarto_xrefs.py::test_website_document_with_cross_document_reference_fails`: temp project
  with `a.qmd` containing `@eq-x` and `b.qmd` defining `{#eq-x}` → exit code 1 naming `a.qmd`.
- `…::test_reference_defined_in_an_included_partial_resolves`: `a.qmd` includes `_p.qmd` which defines
  `{#eq-x}`; `a.qmd` references it → exit 0.
- `…::test_missing_book_directory_fails_closed`.
- `…::test_real_site_has_no_unresolved_references` (runs `main()` in the repo root; expects 0).

## Acceptance Criteria

- [ ] `python3 scripts/check_quarto_xrefs.py` reports a scope that includes the website documents and exits 0.
- [ ] `../evidence/AD-K/xref_census.py.txt` reports 0 unresolved references.
- [ ] Removing a `{#eq-…}` label from any article that references it makes the gate fail.

## Size and Dependencies

S–M (≈120 lines). Independent.

## Reproduction Scripts

- [`xref_census.py.txt`](../evidence/AD-K/xref_census.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
