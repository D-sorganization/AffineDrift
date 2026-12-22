# AD-B-02: Make the Core-Theory "Not Hand-Drawn" Gate Able to Fail

| Field                    | Value                                                                                                       |
| ------------------------ | ----------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-B-02`                                                                                                   |
| Severity                 | High                                                                                                        |
| Category                 | validation-gap                                                                                              |
| Auditor Confidence       | Confirmed-Reproduced                                                                                        |
| Independent Verification | Confirmed by independent verifier                                                                           |
| Domain                   | [AD-B](../domains/AD-B.md) — Mathematical Tool Modules, Figure Generators, Notebooks and Benchmarks         |
| Suggested Issue Template | Bug report                                                                                                  |
| Suggested Labels         | `bug`                                                                                                       |
| Size                     | M                                                                                                           |
| Suggested Assignee       | Low-level agent                                                                                             |
| Wave                     | 1                                                                                                           |
| Depends On               | None                                                                                                        |
| Related                  | None                                                                                                        |
| Shares Files With        | `AD-G-06`                                                                                                   |
| Owner Decision Needed    | No                                                                                                          |
| Prior Coverage           | This is the regression guard added in response to F-AD-001; its effectiveness has not been reviewed before. |
| Baseline Commit          | `d3e1c0dd8822`                                                                                              |

## Verification Notes (Read First)

Written by the reviewer who tried to refute this finding. Where these notes disagree with the text below, the
notes govern.

In a scratch copy I put both original invented curves back into the generators, using `np.exp` and `t**3` so the text differs from the banned strings, and replaced two committed SVGs. All 44 related tests, the figure-provenance check, the figure build check and the claim-audit check still passed. The guard only matches exact strings. Three corrections. The three drift-control-ratio (DCR) SVGs are also pinned by SHA-256 in the claim-audit inventory, so an undetected hand edit is possible only for the six ZTCF and superposition SVGs. `test_dcr_figure_rigor` does compare plotted values with independently derived ones, so DCR is better protected than described. In the fix, collecting lines, bars and quivers would miss the superposition decomposition figure, which draws its arrows with `axis.annotate`. The figures committed today are correct; the defect is in the guard.

## Locations

- `data/core_theory/figure_provenance_manifest.json`
- `scripts/build_core_theory_figures.py` (lines 107-129)
- `scripts/check_core_theory_figure_provenance.py` (lines 84-91)
- `tests/test_core_theory_figures.py` (lines 88-90)
- `tests/test_dcr_figure_rigor.py` (lines 59-90)

## Problem

The guard against a return to hand-drawn curves searches the generator source for three fixed substrings. None of them matches the lines that caused F-AD-001, so restoring those exact lines passes. The companion `--check` mode only confirms that each SVG exists and contains `<svg`. Nothing compares a committed figure with what the generator produces.

## Evidence

```python
def check_generators_not_hand_drawn() -> list[str]:
    errors: list[str] = []
    for gen_path in GENERATORS:
        text = gen_path.read_text(encoding="utf-8")
        for marker in HAND_DRAWN_LITERAL_MARKERS:
            if marker in text:
                errors.append(f"Hand-drawn literal still present in {gen_path.name}: {marker!r}")
    return errors
```

`../evidence/AD-B/check_gate.py.txt` output:

```
markers: ('48.2 / (1 + exp(-25', '850/(1+exp(-32', 'traj_superposed + 18 t')
'v_active = 48.2 / (1.0 + np.exp(-25.0 * (t - 0.19)))' -> flagged by any marker: False
'traj_exact = traj_superposed + 18.0 * t**3 + 120.0 * t**4' -> flagged by any marker: False
check_generators_not_hand_drawn() on generators WITH the original fabricated lines re-added -> []
```

`../evidence/AD-B/check_core_figs.py.txt`: all nine regenerated SVGs differ byte-for-byte from the committed ones (font list and layout offsets), while `check_figures` and `test_build_core_theory_figures_check_passes` pass. Refutation attempt: I checked whether another test pins plotted data. `tests/test_dcr_figure_rigor.py` captures plotted artists for the three DCR builders and compares two fresh builds with each other; nothing does this for the six ZTCF and superposition figures, and nothing compares against the committed files.

## Why It Is Wrong

A check keyed to literal spellings of one past mistake detects only that spelling, and here not even that. The caption rule (`:44-50`) accepts any figure whose caption cites the pin path, whatever the generator plots.

## Impact

The Critical finding of the last review can recur, or a committed SVG can be hand-edited, with every gate green. Today the committed geometry does match the generators (agreement to 1.5e-4 of axis span), so this is a guard defect, not a current figure defect.

## Fix Specification

1. Add `tests/test_core_theory_figure_data.py`. Reuse the `capture_plot` fixture pattern from `tests/test_dcr_figure_rigor.py:59-90` to run each of the six ZTCF and superposition builders and collect every `Line2D` x/y array, bar height and quiver vector.
2. For each builder, assert that every plotted data array equals (to 1e-12) an array returned by `ztcf_figure_series()`, `superposition_breakdown_series()`, `superposition_instantaneous_vectors()` or `superposition_modal_responses()`, up to the unit scaling the builder declares (for example seconds to milliseconds). Arrays that are axis decorations (zero lines, markers at branch times) go in an explicit per-figure allowlist.
3. Add a freshness check to `build_core_theory_figures.py --check`: rebuild each figure into a temporary directory, canonicalise both files (drop `<dc:date>`, element ids, `clip-path` ids and `font-family` attributes; round path coordinates to axes fractions at 1e-3), and fail on any difference.
4. Delete `forbidden_generator_literals` from the manifest and `check_generators_not_hand_drawn` from the script once steps 1–3 are in place; keep the pin-record and caption checks.
5. Regenerate and commit the nine SVGs from the current generators so the freshness check starts clean.

## Tests to Add

- A mutation test: monkeypatch `ztcf_figure_series` to return the true series, then patch the builder's plotted speed with `48.2 / (1.0 + np.exp(-25.0 * (t - 0.19)))`; the data test must fail.
- A test that edits one path coordinate in a copy of a committed SVG and asserts the freshness check reports it.

## Acceptance Criteria

- [ ] Re-adding either original F-AD-001 line to a generator, and plotting it, fails CI.
- [ ] Changing a committed core-theory SVG without changing the generator fails CI.
- [ ] `--check` exits non-zero when a figure is stale and zero on a clean tree.

## Size and Dependencies

M. Independent of other findings.

## Reproduction Scripts

- [`check_core_figs.py.txt`](../evidence/AD-B/check_core_figs.py.txt)
- [`check_gate.py.txt`](../evidence/AD-B/check_gate.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
