# Agent Design Principles

Detailed, review-enforced design standards for code written in this repository.
`AGENTS.md` carries the one-line version of each rule and links here; this is the
canonical prose. Assessments score these principles (see `docs/assessments/`).

## Contents

- [DRY — Don't Repeat Yourself](#dry--dont-repeat-yourself)
- [Design by Contract](#design-by-contract)
- [Orthogonality and Decoupling](#orthogonality-and-decoupling)
- [File and Function Size](#file-and-function-size)
- [Reversibility and Reusability](#reversibility-and-reusability)
- [Law of Demeter](#law-of-demeter)
- [Magic Numbers, Naming, Comments](#magic-numbers-naming-comments)
- [Dead and Deprecated Code](#dead-and-deprecated-code)
- [Project Structure and Architecture Maps](#project-structure-and-architecture-maps)
- [Numerical Code](#numerical-code)
- [MATLAB](#matlab)
- [TDD](#tdd)

## DRY — Don't Repeat Yourself

- Do not duplicate logic across modules, functions, or files.
- Extract shared logic into utility functions, base classes, or shared modules in
  `src/`.
- Extract shared Quarto content into reusable `_includes/` partials or shared `.qmd`
  fragments.
- **Threshold:** any logic block longer than 5 lines appearing in 2 or more locations
  must be refactored. CI tracks adoption via `scripts/check_dry_adoption.py`.

## Design by Contract

- Validate function inputs at API boundaries with explicit precondition checks.
- Use `assert` for internal invariants during development.
- Document preconditions, postconditions, and invariants in docstrings.

## Orthogonality and Decoupling

- No circular imports and no tightly coupled modules.
- Do not mix UI logic with business or calculation logic.
- Changing one module must not require changes in unrelated modules.
- Use dependency injection and Protocols/interfaces where appropriate.

## File and Function Size

**Enforced budgets are per-extension in `config/module_size_budget.json`** and are
checked by `scripts/check_module_size_budget.py` and
`scripts/check_changed_file_size_budget.py`. Violations block the PR. Do not restate
the numbers in prose — they drift from the config, and an agent that splits a file to
satisfy a stale doc number does work the gate never asked for. The known doc-vs-config
discrepancy is tracked in
`docs/development/adversarial-review/2026-10-16/findings/F-AD-016-module-size-budget-is-750-lines-vs-documented-400-two-explic.md`.

Review-enforced shape rules:

- **Function length:** 50 lines is the hard limit, 20 is the target. A PR that
  introduces a longer function is rejected.
- **Parameters:** 4 is the limit, 3 the target. A function that needs more inputs
  takes a dataclass or `TypedDict` instead.
- **Single purpose:** a function doing 2 or more of — build UI widgets, validate input,
  compute business logic, perform I/O, format output — must be split.
- **God functions:** a function over 80 lines, or over 2 distinct responsibilities, must
  be decomposed; over 200 lines is an incident requiring immediate remediation. For UI
  setup use a builder pattern (`_create_menu_bar()`, `_create_toolbar()`, …).

## Reversibility and Reusability

- Do not hard-code file paths, database endpoints, or API URLs. Externalize
  configuration to `.env`, config files, or CLI arguments, and keep decisions swappable
  behind injected seams.
- Write functions generic enough to be reused in other contexts; do not embed
  project-specific assumptions in utilities. Parameterize behavior rather than
  hard-coding it.

## Law of Demeter

- Do not chain attribute access beyond 2 levels (`obj.a.b.c`).
- Use wrapper or delegate methods to encapsulate internal structure.
- Talk to friends, not strangers: call methods only on your own object, parameters,
  objects you created, or direct components.

## Magic Numbers, Naming, Comments

- No unexplained numeric or string literals in logic; extract named module-level
  constants. Scientific constants may stay inline when commented with units
  (`R_GAS = 8.314  # J/(mol·K)`).
- Names reveal intent. No single-letter variables outside loop counters, no
  `process()` / `handle()` / `do_stuff()`. `snake_case` for functions and variables,
  `PascalCase` for classes.
- Comments explain **why**, never restate what the code says. Remove stale or
  inaccurate comments and commented-out code — version control is the archive.
- Every public function and class carries a Google or NumPy style docstring.

## Dead and Deprecated Code

- No `sys.path` hacks in production code.
- `TRACKED_TASK` / `TRACKED_DEFECT` markers may not survive more than one sprint.
- Remove dead code, unused imports, and compatibility shims.

## Project Structure and Architecture Maps

- Layout: `src/`, `tests/`, `docs/assessments/`, `docs/development/`.
- The architecture map is `docs/architecture/C4.md`: non-placeholder Mermaid
  `C4Context` and `C4Container` views, a Feature Map tied to components and test
  evidence, and an Architecture Change Log. Validate with
  `python scripts/architecture_map_contract.py` before opening architectural PRs.
- `docs/codemap.md` is the local navigation guide.

## Numerical Code

Vectorization and profiling patterns live in
`docs/development/performance-tuning-guide.md`. Additional constraints:

- Do not use Python `for` loops over NumPy arrays, and do not nest Python loops more
  than 2 deep for numerical work — use broadcasting, `np.where`, `np.vectorize`,
  `np.einsum`.
- Build C-order (row-major) arrays and iterate row-major for cache efficiency; prefer
  views over copies.
- Use `scipy.sparse` when more than 70% of elements are zero; precompute loop-invariant
  values; `@functools.lru_cache` expensive repeated work; `numba.jit` only for hot inner
  loops that cannot be vectorized.
- Batch I/O rather than reading or writing record by record, and profile
  (`cProfile`, `line_profiler`, `pytest-benchmark`) before optimizing.

## MATLAB

`src/tools/matlab_utilities/` and `src/tools/matlab_code_analyzer_gui/` hold the only
non-Python scientific code in the repository.

- Structure: `main.m`, `src/functions/`, `src/classes/`, `tests/`.
- Document each function in a clear comment block.
- Test with MATLAB `functiontests`.
- Never commit `.asv` or `.m~` scratch files.

## TDD

New code is written RED → GREEN → REFACTOR: a failing test that names the behavior, the
minimum production code to pass it, then a cleanup that keeps the suite green. Coverage
is governed by the single floor in `pyproject.toml`; never pass a CLI override — see
`docs/development/testing-guide.md`. Every new Python utility in `src/` gets a
`tests/` module, and every new interactive JavaScript feature gets a Jest test.
