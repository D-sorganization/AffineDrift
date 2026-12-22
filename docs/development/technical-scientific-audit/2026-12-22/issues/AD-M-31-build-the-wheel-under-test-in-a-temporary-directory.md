# AD-M-31: Build the Wheel Under Test in a Temporary Directory

| Field                    | Value                                                                 |
| ------------------------ | --------------------------------------------------------------------- |
| Audit ID                 | `AD-M-31`                                                             |
| Severity                 | Medium                                                                |
| Category                 | validation-gap                                                        |
| Auditor Confidence       | Confirmed-By-Reading                                                  |
| Independent Verification | Not independently re-verified                                         |
| Domain                   | [AD-M](../domains/AD-M.md) — Findings Still Open From Earlier Reviews |
| Suggested Issue Template | Bug report                                                            |
| Suggested Labels         | `bug`                                                                 |
| Size                     | S                                                                     |
| Suggested Assignee       | Low-level agent                                                       |
| Wave                     | 2                                                                     |
| Depends On               | None                                                                  |
| Related                  | None                                                                  |
| Shares Files With        | None                                                                  |
| Owner Decision Needed    | No                                                                    |
| Prior Coverage           | F-AD-011 (still present, unchanged)                                   |
| Baseline Commit          | `d3e1c0dd8822`                                                        |

## Locations

- `tests/test_wheel_packaging.py` (lines 21-38, 22-25)

## Problem

The packaging test reuses any wheel already in `dist/`. After the first run it tests an old build, and it writes
into the repository root.

## Evidence

`tests/test_wheel_packaging.py:22-25`: "Return latest wheel in dist/, building one if none exists." …
`wheels = list(dist_dir.glob("affinedrift-*.whl")) if dist_dir.exists() else []` / `if not wheels:`.

## Why It Is Wrong

A packaging regression introduced after the first local run is invisible until `dist/` is deleted by hand. CI
starts clean, so the failure appears only there.

## Impact

False local passes on package-data and discovery changes.

## Fix Specification

1. Replace `_get_or_build_wheel()` with a module-scoped fixture `built_wheel(tmp_path_factory)` that runs `python -m pip wheel --no-deps -w <tmp> .` and returns the single wheel in `<tmp>`.
2. Keep the `python -m build` fallback, pointed at the same temporary directory.
3. Set `cwd=REPO_ROOT` for the build but pass a temporary build directory so no `build/` or `*.egg-info` is written to the repository; if setuptools insists, copy the tracked tree (`git ls-files`) to the temporary directory first.
4. Do not mark the test slow to hide the build time without checking that CI still runs it.

## Tests to Add

- `tests/test_wheel_packaging.py::test_stale_dist_wheel_is_ignored`: with a decoy `affinedrift-0.0.0-py3-none-any.whl` in a temporary `dist/`, the fixture does not return it.

## Acceptance Criteria

- [ ] Running the test twice builds twice and leaves `git status --short --ignored` unchanged for `dist/` and `build/`.

## Size and Dependencies

S. Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
