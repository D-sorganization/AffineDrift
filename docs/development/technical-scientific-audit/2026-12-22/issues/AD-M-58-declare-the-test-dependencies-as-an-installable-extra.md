# AD-M-58: Declare the Test Dependencies as an Installable Extra

| Field                    | Value                                                                 |
| ------------------------ | --------------------------------------------------------------------- |
| Audit ID                 | `AD-M-58`                                                             |
| Severity                 | Low                                                                   |
| Category                 | architecture                                                          |
| Auditor Confidence       | Confirmed-Reproduced                                                  |
| Independent Verification | Not independently re-verified                                         |
| Domain                   | [AD-M](../domains/AD-M.md) — Findings Still Open From Earlier Reviews |
| Suggested Issue Template | Bug report                                                            |
| Suggested Labels         | `bug`                                                                 |
| Size                     | S                                                                     |
| Suggested Assignee       | Low-level agent                                                       |
| Wave                     | 3                                                                     |
| Depends On               | None                                                                  |
| Related                  | None                                                                  |
| Shares Files With        | `AD-B-06`, `AD-M-28`, `AD-M-30`                                       |
| Owner Decision Needed    | No                                                                    |
| Prior Coverage           | F-AD-027 (still present, unchanged)                                   |
| Baseline Commit          | `d3e1c0dd8822`                                                        |

## Locations

- `CONTRIBUTING.md`
- `pyproject.toml` (lines 36-38)
- `requirements.txt`
- `tests/test_affine_control/test_ztcf_zvcf_nullspace_5122.py`
- `tests/test_stub_notebooks.py` (lines 14-16)

## Problem

Some tests import `hypothesis`, `nbformat` and `nbclient` at module level. `pip install -e .` installs none of them
and there is no `test` extra.

## Evidence

`pyproject.toml:36-38` defines only the `media` extra. In an environment with the declared dependencies but without
Hypothesis, collecting `tests/test_affine_control/test_ztcf_zvcf_nullspace_5122.py` stopped with a
`ModuleNotFoundError` during this audit.

## Why It Is Wrong

A documented install followed by `pytest` ends in a collection error.

## Impact

Contributor friction only; CI installs `requirements.txt`.

## Fix Specification

1. Add `test = ["pytest", "pytest-cov", "pytest-timeout", "hypothesis", "nbformat", "nbclient"]` to `[project.optional-dependencies]`, with the lower bounds from `requirements.txt`.
2. Document `pip install -e ".[test]"` in `CONTRIBUTING.md`.
3. Do not add `importorskip`; that would silently skip governed notebook tests.

## Tests to Add

- `tests/test_wheel_packaging.py::test_test_extra_covers_test_imports`: parse top-level third-party imports in `tests/` and check that each belongs to the core dependencies, the `test` extra or a short documented list.

## Acceptance Criteria

- [ ] `pytest --collect-only` succeeds after `pip install -e ".[test]"`, except for tests that need PyQt6.

## Size and Dependencies

S. Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
