"""Reproduce-or-retire probe for AffineDrift#6335: mid-span frozen-reaction rejection.

The #6334 disclosure claimed ``verify_rollout_ledger_conservation`` rejects a
frozen-reaction switch that fires mid-span with a nonzero held force (6e-7 to 2e-3 J
against the 1e-9 J work-energy tolerance). #6346 fixed the verifier by charging the held
reaction as exact work, so the formerly rejected cells now close at the same tolerance.
Only the coarsest sweep cell (dt 2.5e-3 s) still rejects. These tests pin both outcomes,
check that every probe cell is validated fail-closed, and check that verdicts are
recomputed by the live verifier (a forged channel flips a closed cell to rejected).
"""

from __future__ import annotations

import pytest

from src.affine_control.midspan_switch_probe import (
    AXIS_ENUMERATION,
    BASELINE_STATE,
    DISCLOSURE_ERROR_MAX_J,
    DISCLOSURE_ERROR_MIN_J,
    MATRIX_CELL_COUNT,
    TEACHING_DEFAULT_STATE,
    TOLERANCE_J,
    MidspanProbeCell,
    MidspanProbeSettingsError,
    bundle_for_cell,
    classify_bundle,
    probe_matrix,
    run_probe_cell,
)

BASELINE_DT_S = 1.25e-4


def _cell(
    frac: float, scale: float, dt_s: float, state_id: str = BASELINE_STATE
) -> MidspanProbeCell:
    return MidspanProbeCell(state_id=state_id, switch_fraction=frac, force_scale=scale, dt_s=dt_s)


@pytest.mark.parametrize(
    ("frac", "dt_s"),
    [
        (0.25, BASELINE_DT_S),
        (0.5, 2.5e-4),
        (0.5, BASELINE_DT_S),
        (0.5, 6.25e-5),
        (0.5, 3.125e-5),
        (0.5, 2.5e-6),  # span/10000: formerly regrew from ill-conditioned weights
        (0.0, BASELINE_DT_S),  # formerly 1.149e-9 J, just over the gate
    ],
)
def test_formerly_rejected_cells_close(frac: float, dt_s: float) -> None:
    scale = 1.0
    record = run_probe_cell(_cell(frac, scale, dt_s))
    assert record.verdict == "closed", record.detail
    assert record.error_J is not None
    assert record.error_J <= TOLERANCE_J
    assert record.tolerance_J == TOLERANCE_J


def test_coarsest_timestep_cell_still_rejects() -> None:
    """At dt 2.5e-3 s (ten intervals) the gate still rejects, inside the disclosed band."""
    record = run_probe_cell(_cell(0.5, 1.0, 2.5e-3))
    assert record.verdict == "rejected"
    assert record.error_J is not None
    assert DISCLOSURE_ERROR_MIN_J <= record.error_J <= DISCLOSURE_ERROR_MAX_J
    assert "work-energy balance failed" in record.detail


@pytest.mark.parametrize(
    ("frac", "scale", "dt_s"),
    [
        (1.0, 1.0, BASELINE_DT_S),  # switch on the final sample: no interval carries it
        (0.5, 2.0, BASELINE_DT_S),  # trajectory never presses the wall at this switch
        (0.0, 0.5, BASELINE_DT_S),
        (0.75, 1.0, BASELINE_DT_S),
    ],
)
def test_quiescent_control_cells_close(frac: float, scale: float, dt_s: float) -> None:
    record = run_probe_cell(_cell(frac, scale, dt_s))
    assert record.verdict == "closed"
    assert record.error_J is not None
    assert record.error_J <= TOLERANCE_J


def test_default_teaching_state_closes_midspan() -> None:
    """Why the original #6335 probe missed it: defaults never hold a nonzero force."""
    for frac in (0.25, 0.5):
        record = run_probe_cell(_cell(frac, 1.0, BASELINE_DT_S, state_id=TEACHING_DEFAULT_STATE))
        assert record.verdict == "closed", f"frac={frac}"


@pytest.mark.parametrize(
    "bad",
    [
        _cell(0.5, 1.0, 0.0),
        _cell(0.5, 1.0, -1e-4),
        _cell(0.5, 1.0, float("inf")),
        _cell(0.5, 1.0, float("nan")),
        _cell(0.5, 1.0, 0.03),  # timestep larger than the 0.025 s span
        _cell(0.5, 1.0, True),  # bool is not a timestep
        _cell(True, 1.0, BASELINE_DT_S),  # bool True would sneak in as fraction 1.0
        _cell(0.5, True, BASELINE_DT_S),  # bool True would sneak in as scale 1.0
        _cell(-0.01, 1.0, BASELINE_DT_S),
        _cell(1.5, 1.0, BASELINE_DT_S),
        _cell(float("nan"), 1.0, BASELINE_DT_S),
        _cell(0.5, -1.0, BASELINE_DT_S),
        _cell(0.5, float("inf"), BASELINE_DT_S),
        _cell(0.5, "1", BASELINE_DT_S),
        _cell(0.5, 1.0, "1.25e-4"),
        MidspanProbeCell(state_id="nope", switch_fraction=0.5, force_scale=1.0, dt_s=BASELINE_DT_S),
    ],
)
def test_probe_refuses_malformed_cells(bad: MidspanProbeCell) -> None:
    with pytest.raises(MidspanProbeSettingsError):
        run_probe_cell(bad)


def test_probe_refuses_nested_settings_flat() -> None:
    nested: list = []
    nested.append(nested)
    with pytest.raises(MidspanProbeSettingsError):
        run_probe_cell(_cell(0.5, 1.0, nested))  # type: ignore[arg-type]


def test_forged_bundle_is_rejected_by_live_recompute() -> None:
    """The harness verdict is the verifier's own recomputation, never a stored stamp."""
    cell = _cell(1.0, 1.0, BASELINE_DT_S)
    honest = classify_bundle(cell, bundle_for_cell(cell))
    assert honest.verdict == "closed"
    forged = bundle_for_cell(cell)
    energies = list(forged["E_mech"])  # type: ignore[arg-type]
    energies[len(energies) // 2] += 1e-3
    forged["E_mech"] = energies
    assert classify_bundle(cell, forged).verdict == "rejected"


def test_matrix_enumerates_every_axis_and_rejects_only_the_coarse_cell() -> None:
    records = probe_matrix()
    assert len(records) == MATRIX_CELL_COUNT
    keys = [
        (r.cell.state_id, r.cell.switch_fraction, r.cell.force_scale, r.cell.dt_s) for r in records
    ]
    assert len(set(keys)) == len(records)
    assert all(r.tolerance_J == TOLERANCE_J for r in records)
    rejected = [r.cell for r in records if r.verdict == "rejected"]
    assert rejected == [_cell(0.5, 1.0, 2.5e-3)]
    assert AXIS_ENUMERATION["dt_s"]  # axes recorded before running


def test_matrix_verdicts_are_deterministic() -> None:
    cells = [
        _cell(0.25, 1.0, BASELINE_DT_S),
        _cell(1.0, 1.0, BASELINE_DT_S),
        _cell(0.5, 1.0, 2.5e-5),
    ]
    first = [run_probe_cell(c) for c in cells]
    second = [run_probe_cell(c) for c in cells]
    assert [r.verdict for r in first] == [r.verdict for r in second]
    assert [r.error_J for r in first] == [r.error_J for r in second]
