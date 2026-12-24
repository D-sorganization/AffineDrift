# AD-G-06: Draw All Four Vectors in the Superposition Parallelogram Figure

| Field                    | Value                                                                                                                        |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-G-06`                                                                                                                    |
| Severity                 | Medium                                                                                                                       |
| Category                 | implementation-bug                                                                                                           |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                         |
| Independent Verification | Not independently re-verified                                                                                                |
| Domain                   | [AD-G](../domains/AD-G.md) — Core Theory Articles: Affine Decomposition, Drift/Control, ZTCF/ZVCF, Superposition, Null Space |
| Suggested Issue Template | Bug report                                                                                                                   |
| Suggested Labels         | `bug`                                                                                                                        |
| Size                     | S                                                                                                                            |
| Suggested Assignee       | Low-level agent                                                                                                              |
| Wave                     | 2                                                                                                                            |
| Depends On               | None                                                                                                                         |
| Related                  | `AD-G-11`                                                                                                                    |
| Shares Files With        | `AD-B-02`, `AD-G-03`, `AD-G-11`                                                                                              |
| Owner Decision Needed    | No                                                                                                                           |
| Prior Coverage           | overlaps F-AD-001 (figure is now computed, but the published artifact does not show what its caption and description say)    |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                               |

## Locations

- `articles/figures/core_theory/fig_superposition_decomposition.svg`
- `articles/superposition.qmd` (lines 188-193, 192)
- `data/core_theory/figure_provenance_manifest.json`
- `scripts/core_theory_figures/superposition.py` (lines 35-67, 44-60)

## Problem

The caption calls the figure an "Acceleration Parallelogram" and the long description says the two input increments "are the adjacent sides". The published SVG contains only the drift arrow and the combined arrow. The two increment arrows are never drawn because the axis limits are computed from the drift tip and the combined tip only, and Matplotlib suppresses an annotation whose `xy` lies outside the axes. The arrow labels built in the loop are discarded (`_label`), so the two remaining arrows are also unlabelled.

## Evidence

`scripts/core_theory_figures/superposition.py:44-60`:

```python
        for start, delta, color, _label in (
            ((0, 0), a0, SLATE_GRAY, r"Drift $\ddot q_0$"),
            (a0, du1, PRIMARY_BLUE, r"$\Delta \ddot q_1$"),
            (a0, du2, ACCENT_ORANGE, r"$\Delta \ddot q_2$"),
            ((0, 0), combined, SAGE_GREEN, r"$\ddot q(\tau_1+\tau_2)$"),
        ):
            end = (start[0] + delta[0], start[1] + delta[1])
            axis.annotate("", xy=end, xytext=start, arrowprops={...})
        axis.set_xlim(
            min(0, a0[0], combined[0]) - 0.3, max(a0[0] + du1[0] + du2[0], combined[0]) + 0.4
        )
```

`articles/superposition.qmd:192`: "Increments $\Delta a_1 = M^{-1}B_1 u_1$ and $\Delta a_2 = M^{-1}B_2 u_2$ are the adjacent sides."

Reproduction (`../evidence/AD-G/parallelogram_check.py.txt`, regenerates the figure with the repo's own builder and inspects both SVGs):

```text
a0 = [-0.7709  2.5089]  du1 = [ 2.6157 -3.6448]  du2 = [-1.8224  6.5394]  combined = [0.0224 5.4035]
xlim = [-1.0709  0.4224]  ylim = [-0.5     5.8035]
tip a0+du1    = [ 1.8448 -1.1359]  inside axes: False
tip a0+du2    = [-2.5933  9.0483]  inside axes: False
tip a0        = [-0.7709  2.5089]  inside axes: True
tip combined  = [0.0224 5.4035]  inside axes: True
regenerated {'gray drift': 3, 'blue du1': 0, 'orange du2': 0, 'green total': 3} | text nodes: 17
committed {'gray drift': 3, 'blue du1': 0, 'orange du2': 0, 'green total': 3} | text nodes: 17
```

## Why It Is Wrong

`a0 + du1 + du2` is the combined tip, so the limit expression never sees the intermediate corners `a0 + du1` and `a0 + du2`. With `xycoords="data"` and default `annotation_clip=None`, Matplotlib draws an annotation only when `xy` is inside the axes. Refutation attempt: I checked that the colours are not merely renamed — the SVG has exactly two arrow patches and its only text is tick labels, axis labels and the title.

## Impact

The article's first figure for its central identity shows two unlabelled arrows that do not visibly add to anything; the alt text ("matches the parallelogram sum to machine precision") and long description describe geometry that is not in the image. `tests/test_core_theory_figures.py` checks existence, size budget and alt text only, so the gate cannot fail on this.

## Fix Specification

1. In `build_superposition_decomposition`:
   - Compute `corners = np.array([(0, 0), a0, a0 + du1, a0 + du2, a0 + du1 + du2])` and set `xlim`/`ylim` from `corners.min(axis=0) - pad`, `corners.max(axis=0) + pad` (`pad = 0.5`).
   - Draw the two opposite sides as thin dashed lines (`a0+du1 → a0+du1+du2`, `a0+du2 → a0+du1+du2`) so the parallelogram closes on the combined tip.
   - Use the label strings: add a legend from proxy `matplotlib.lines.Line2D` handles in the four colours, or `axis.text` at each arrow midpoint.
   - Keep `svg.hashsalt` and `_clean_svg` so the output stays deterministic.
2. Regenerate with `python3 scripts/build_core_theory_figures.py` and commit the SVG; update `data/core_theory/figure_provenance_manifest.json` if it stores a digest.
3. Do NOT fix this by setting `annotation_clip=False` alone — arrows would then run outside the frame.

## Tests to Add

- `tests/test_core_theory_figures.py::test_parallelogram_draws_all_four_vectors` — read the committed SVG; assert each of `#5c6773`, `#17608a`, `#a34716`, `#2a7f62` occurs at least once (case-insensitive).
- `…::test_parallelogram_limits_contain_every_corner` — call `superposition_instantaneous_vectors()`, build the figure into `tmp_path`, and assert the five corners lie inside the limits (expose the limits through a small pure helper `parallelogram_limits(vectors) -> (xlim, ylim)` and test that helper; expected corners from the pin: (−0.7709, 2.5089), (1.8448, −1.1359), (−2.5933, 9.0483), (0.0224, 5.4035), tolerance 1e-3).
- `…::test_parallelogram_has_vector_labels` — SVG contains the four label strings.

## Acceptance Criteria

- [ ] The committed SVG contains four arrows in four colours, a legend or labels, and the closing sides.
- [ ] `python3 scripts/build_core_theory_figures.py --check` passes.
- [ ] The new tests fail on the current SVG and pass after regeneration.

## Size and Dependencies

S. Independent. If AD-G-11 is done in the same PR, one figure regeneration covers both.

## Reproduction Scripts

- [`parallelogram_check.py.txt`](../evidence/AD-G/parallelogram_check.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
