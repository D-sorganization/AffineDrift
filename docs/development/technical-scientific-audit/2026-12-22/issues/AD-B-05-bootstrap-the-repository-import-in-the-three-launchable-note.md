# AD-B-05: Bootstrap the Repository Import in the Three Launchable Notebooks

| Field                    | Value                                                                                               |
| ------------------------ | --------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-B-05`                                                                                           |
| Severity                 | Medium                                                                                              |
| Category                 | implementation-bug                                                                                  |
| Auditor Confidence       | Confirmed-Reproduced                                                                                |
| Independent Verification | Not independently re-verified                                                                       |
| Domain                   | [AD-B](../domains/AD-B.md) — Mathematical Tool Modules, Figure Generators, Notebooks and Benchmarks |
| Suggested Issue Template | Bug report                                                                                          |
| Suggested Labels         | `bug`                                                                                               |
| Size                     | S                                                                                                   |
| Suggested Assignee       | Low-level agent                                                                                     |
| Wave                     | 2                                                                                                   |
| Depends On               | None                                                                                                |
| Related                  | `AD-B-01`, `AD-B-04`                                                                                |
| Shares Files With        | `AD-B-01`, `AD-B-04`, `AD-D-03`, `AD-E-01`, `AD-M-07`                                               |
| Owner Decision Needed    | No                                                                                                  |
| Prior Coverage           | Not covered.                                                                                        |
| Baseline Commit          | `d3e1c0dd8822`                                                                                      |

## Locations

- `books/control-is-motion.qmd` (lines 123)
- `books/tangent-space-methods.qmd` (lines 85)
- `environment.yml` (lines 13-17)
- `tests/test_stub_notebooks.py` (lines 73-79)

## Problem

Each notebook begins with `from src.affine_control… import …`. That resolves only when the kernel's working directory is the repository root. Colab opens the single `.ipynb` with no checkout, and Binder starts the kernel in the notebook's directory with only `requirements.txt` installed, so the first cell raises in both.

## Evidence

Running the first code cell from a directory other than the repository root, with no `PYTHONPATH`:

```
first code cell without repo root on sys.path -> ModuleNotFoundError No module named 'src'
```

`environment.yml` installs `-r requirements.txt` and nothing else; there is no `postBuild`, no `pip install -e .`. The CI test calls `NotebookClient(nb, timeout=60, kernel_name="python3").execute()` with no working directory, so the kernel inherits pytest's (the repository root) and the import succeeds there. Refutation attempt: I searched the notebooks for a clone or install cell and the book pages for setup instructions; none exist.

## Why It Is Wrong

The test exercises a working directory that neither advertised launch path uses.

## Impact

All three "Open Notebook in Colab" buttons and the Binder badge lead to a notebook that fails on its first cell.

## Fix Specification

1. Insert a new first code cell in each of the three notebooks that locates the repository root: walk up from `Path.cwd()` until a directory containing `src/affine_control` is found and insert it in `sys.path`; if none is found and `google.colab` is importable, shallow-clone the repository at the commit pinned in the book link into `/content/AffineDrift`, `pip install -r requirements.txt`, and insert that path.
2. Add `postBuild` (or a `pip: - -e .` line in `environment.yml`, if the package metadata supports it) so Binder kernels can import `src` from any directory.
3. Change `test_priority_notebooks_execute_top_to_bottom` to execute with `resources={"metadata": {"path": str(notebook_path.parent)}}` so CI runs from the notebook's own directory.

## Tests to Add

- The modified execution test in step 3 (fails today, passes after step 1).

## Acceptance Criteria

- [ ] Each priority notebook executes with the kernel started in `notebooks/geometry_of_motion/`.
- [ ] A manual Colab launch from the book link runs the first cell (record the check in the PR handoff; it cannot be automated here).

## Size and Dependencies

S. Touches the same cells as AD-B-01 and AD-B-04; land together or in sequence.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
