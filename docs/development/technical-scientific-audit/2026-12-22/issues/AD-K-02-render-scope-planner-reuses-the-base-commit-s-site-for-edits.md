# AD-K-02: Render-Scope Planner Reuses the Base Commit's Site for Edits to Included Sources, `_metadata.yml`, Extensions and Templates

| Field                    | Value                                                                                                                            |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-K-02`                                                                                                                        |
| Severity                 | Medium                                                                                                                           |
| Category                 | validation-gap                                                                                                                   |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                             |
| Independent Verification | Partially confirmed by independent verifier (see Verification Notes)                                                             |
| Domain                   | [AD-K](../domains/AD-K.md) — Website Implementation: Interactive Simulations, Build, Service Worker, Accessibility, CI and Gates |
| Suggested Issue Template | Bug report                                                                                                                       |
| Suggested Labels         | `bug`                                                                                                                            |
| Size                     | M                                                                                                                                |
| Suggested Assignee       | Senior agent or interactive session                                                                                              |
| Wave                     | 2                                                                                                                                |
| Depends On               | None                                                                                                                             |
| Related                  | `AD-K-05`                                                                                                                        |
| Shares Files With        | `AD-D-03`, `AD-H-08`, `AD-K-03`, `AD-K-05`, `AD-L-08`, `AD-L-12`, `AD-M-06`, `AD-M-07`                                           |
| Owner Decision Needed    | No                                                                                                                               |
| Prior Coverage           | None. The 2026-10-16 gate table lists the E2E lane as "Real when site-facing files                                               |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                   |

## Verification Notes (Read First)

Written by the reviewer who tried to refute this finding. Where these notes disagree with the text below, the
notes govern.

The planner defect is real. I committed an edit to each of 56 non-rendered inputs in a scratch clone and ran the planner: 34 returned `reuse`, including `PARAMETERS.md`, `NOTATION.md`, `articles/_metadata.yml` and the status extension. Corrections: the deploy workflow does have an accessibility step. It renders the whole site from scratch, then runs `verify-public-site.js`, which fails on axe violations by default, before upload. A defect hidden by reuse would therefore normally be caught after merge but before publication, though the Playwright specs do not run there. For `PARAMETERS.md`, `NOTATION.md`, `_metadata.yml`, the extension and templates, the path filter skips the pull-request browser lane, so stale pages are tested in the merge queue instead. I found no page using `_templates/`, so reuse looks right for it. Replaying 49 local commits found no missed include. Reuse also needs an exact base-commit cache.

## Locations

- `.github/workflows/ci-standard.yml` (lines 758-761)
- `.github/workflows/seed-quarto-e2e-cache.yml`
- `_quarto.yml`
- `scripts/quarto_cache_key.py`
- `scripts/quarto_render_git.py` (lines 114-128)
- `scripts/quarto_render_scope.py` (lines 27-29)
- `tests/test_quarto_render_scope.py` (lines 167-171)

## Problem

On a render-cache miss the E2E lane asks `scripts.quarto_render_scope plan` whether it can restore the base
commit's `_site/` instead of rendering. The planner returns `reuse` whenever no changed path is (a) in the
`project.render` list, (b) "sensitive" (`_quarto.yml`, `css/`, `js/`, `_includes/`, `references/`, `*.lua`,
`*.bib`, a `project.resources` match, a post-render script) or (c) binary. Files that are pulled into
published pages with `{{< include >}}` but are themselves excluded from the render list fall through all
three tests, as do directory-level `_metadata.yml`, `_extensions/*/_extension.yml` and `_templates/**`. For
such a change the workflow restores the base render, skips `quarto render`, runs Playwright, axe and the
claim-audit publication check against the base commit's pages, and then saves that stale tree under the
head commit's exact cache key.

## Evidence

`scripts/quarto_render_scope.py:27-29, 94-100`:

```python
_SENSITIVE_EXACT = frozenset({"_quarto.yml", ".quarto-version", "styles.css", "custom.scss"})
_SENSITIVE_PREFIXES = ("css/", "js/", "_includes/", "references/", "filters/")
_SENSITIVE_SUFFIXES = (".css", ".scss", ".lua", ".bib")
...
    edited = tuple(
        change.path
        for change in changes
        if change.path in catalog.rendered and change.status == "M"
    )
    if not edited:
        return RenderScope(MODE_REUSE, ())
```

`.github/workflows/ci-standard.yml:758-761` (save condition) — the reused tree is written under the head key:

```yaml
(steps.full_render.outcome == 'success' ||
steps.incremental_render.outcome == 'success' ||
(steps.render_scope.outputs.mode == 'reuse' &&
steps.quarto_base_cache.outputs.cache-hit == 'true'))
```

`tests/test_quarto_render_scope.py:167-171` pins the behaviour without asking whether the file is included:

```python
def test_unpublished_qmd_outside_the_render_list_reuses_the_base_site() -> None:
    change = _edit("drafts/note.qmd", _PAGE, _PAGE.replace("Body.", "Updated."))
    scope = plan_render_scope((change,), _catalog("page.qmd"), {"page.qmd": _PAGE})

    assert scope.mode == "reuse"
```

Reproduction 1 (`../evidence/AD-K/render_scope_git_shape.py.txt`: real `catalog_from_repo`, `FileChange(path, "M")`
exactly as `quarto_render_git._change_from_record` builds it for a modified text file outside the render
list):

```text
reuse    PARAMETERS.md
reuse    NOTATION.md
reuse    articles/proximal_distal_companion/chapters/ch05_speed_energy_power.qmd
reuse    articles/The_Geometry_of_Motion/quarto/volume2_content.qmd
reuse    articles/_metadata.yml
reuse    _extensions/status/_extension.yml
reuse    _templates/partials/laymans-terms.html
reuse    _templates/latex_article.html
```

Reproduction 2 (`../evidence/AD-K/render_scope_census.py.txt`: transitive `{{< include >}}` closure from every rendered
document, then the planner on each target that is not itself in the render list):

```text
include targets reachable from rendered pages: 180
  of which NOT in the render list: 56
  planner mode 'reuse': 34 files; e.g.
      NOTATION.md  <- included by ['pages/notation.qmd']
      PARAMETERS.md  <- included by ['pages/parameters.qmd']
      articles/The_Geometry_of_Motion/quarto/volume2_content.qmd  <- included by ['articles/The_Geometry_of_Motion/quarto/volume2.qmd']
      articles/proximal_distal_companion/chapters/ch01_follow_the_energy.qmd  <- included by ['articles/proximal-distal-a-journey-through-the-swing.qmd']
  planner mode 'full': 22 files; e.g.
      _includes/control-affine-attribution-boundary.qmd  <- included by ['articles/affine-nature-golf-swing.qmd']
  reuse-class files by top directory: {'articles/proximal_distal_companion': 30, 'NOTATION.md/': 1, 'PARAMETERS.md/': 1, 'articles/The_Geometry_of_Motion': 1, 'critiques/_generated': 1}
```

The exclusions that create the class are in `_quarto.yml` (`!articles/proximal_distal_companion/chapters/**/*.qmd`,
`!articles/The_Geometry_of_Motion/quarto/volume2_content.qmd`).

Refutation attempts: (a) the existing include handling (`_with_dependents`) only runs when at least one
_rendered_ document was edited, so it never sees these; (b) `_is_render_path` replays the render patterns and
the last matching pattern for the chapters is the `!` exclusion, so they are not "render paths"; (c) the
`seed-quarto-e2e-cache.yml` workflow on `main` uses the same planner and the same save condition, so the base
cache later pull requests restore is built the same way; (d) the deploy workflow does a fresh full render, so
the _published_ site is not stale — the gap is in what CI verified.

## Why It Is Wrong

The planner's own contract (module docstring) is that "a reuse must be provable from the text diff". An edit
to a file that is textually included into a rendered page changes that page's HTML, and `_metadata.yml`
supplies format options to every page in its directory, so reuse is not provable for them. The gate then
reports success on content it never built.

## Impact

For edits confined to these files — the canonical parameter and notation tables, every chapter of the
proximal–distal companion book, Geometry of Motion volume 2 content, directory metadata, extension and
template files — a pull request and its merge-group run show green Playwright, axe (WCAG) and claim-audit
coverage results that describe the previous commit. Because the stale tree is saved under the new commit's
key and the same planner seeds `main`, later incremental renders are layered on a site that never contained
the edit; the staleness persists until some unrelated change forces a full render. First real render of the
change happens in `deploy-website.yml`, which has no axe step.

## Fix Specification

1. `scripts/quarto_render_scope.py`: add `include_targets: frozenset[str] = frozenset()` to `RenderCatalog`.
   In `catalog_from_repo`, compute it as the transitive closure of `_INCLUDE_RE` targets starting from every
   file in `rendered` (reuse `_resolve_include`; additionally resolve targets that start with `/` relative to
   the project root — `_resolve_include` currently returns `None` for them). Read files with
   `encoding="utf-8"`; on `UnicodeDecodeError` or a missing target, raise `ScopeError` (fail closed → the
   workflow falls back to a full render only if you also map that error to `mode=full` in `_cmd_plan`; do
   that explicitly).
2. In `_is_blocking`, before the `rendered` test, return `True` when any of `paths` is in
   `catalog.include_targets` and not in `catalog.rendered`. (Full render is the safe choice; computing the
   includers for an incremental render is an optional follow-up.)
3. Extend sensitivity: add `_SENSITIVE_BASENAMES = frozenset({"_metadata.yml", "_metadata.yaml", "_variables.yml", "_brand.yml"})`
   checked against `Path(path).name`, and add `"_extensions/"`, `"_templates/"` to `_SENSITIVE_PREFIXES`.
   Also treat every file referenced by `format.html.include-in-header`, `include-before-body`,
   `include-after-body`, `template`, `template-partials` in `_quarto.yml` and in each `_metadata.yml` as
   `extra_sensitive` (parse with `yaml.safe_load`, same as the existing post-render handling).
4. `scripts/quarto_cache_key.py`: change `_KEY_PREFIX` from `"quarto-render-v3-"` to `"quarto-render-v4-"`
   so every cache that may hold a stale reuse is abandoned. Both workflows call this script, so no workflow
   edit is needed for the bump.
5. `tests/test_quarto_render_scope.py`: keep the "unpublished and not included → reuse" case but rename it;
   add the cases below. Update the fake `_catalog` helper to accept `include_targets`.
6. Do not widen `MAX_INCREMENTAL_DOCUMENTS`, and do not special-case the 34 paths by name.

## Tests to Add

In `tests/test_quarto_render_scope.py`:

- `test_edit_to_an_included_unrendered_partial_uses_the_full_render`: catalog with
  `rendered={"book.qmd"}`, `book.qmd` containing `{{< include chapters/ch01.qmd >}}`,
  change `FileChange("chapters/ch01.qmd", "M")` → `mode == "full"`.
- `test_directory_metadata_extension_and_template_edits_use_the_full_render`: parametrised over
  `articles/_metadata.yml`, `_extensions/status/_extension.yml`, `_templates/partials/header.html` →
  `"full"`.
- `test_real_catalog_never_reuses_for_an_included_source`: `catalog_from_repo(REPO)`; for every path in
  `catalog.include_targets - catalog.rendered` assert the plan is not `"reuse"`; assert explicitly for
  `PARAMETERS.md` and `NOTATION.md`. (Today 34 paths fail this test.)
- `tests/test_quarto_cache_key.py`: assert the prefix is `quarto-render-v4-`.

## Acceptance Criteria

- [ ] `../evidence/AD-K/render_scope_census.py.txt` reports 0 files in planner mode `reuse`.
- [ ] `PARAMETERS.md`, `NOTATION.md`, `articles/_metadata.yml`, `_extensions/status/_extension.yml`,
      `_templates/latex_article.html` all plan as `full`.
- [ ] A change to `README.md` or `src/affine_control/golf_model.py` alone still plans as `reuse`.
- [ ] Cache key prefix bumped; first CI run after merge performs a full render.

## Size and Dependencies

M (≈150 lines with tests). Land before or together with AD-K-05 so both path classifiers agree.

## Reproduction Scripts

- [`render_scope_census.py.txt`](../evidence/AD-K/render_scope_census.py.txt)
- [`render_scope_git_shape.py.txt`](../evidence/AD-K/render_scope_git_shape.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
