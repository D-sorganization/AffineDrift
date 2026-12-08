"""Figures 2 and 4: propagated couple bands, truncation, and zero-lag filtering."""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pytest
from scipy.signal import lfilter

from src.alpha_war.couple_bands import (
    ID_FREE_TORQUE_SIGMA_NM,
    PROPAGATION_METHOD,
    GripSample,
    propagate_couple_sigma_nm,
)
from src.alpha_war.figures import fig_couple_timeseries, fig_filter_sweep
from src.alpha_war.filter_sweep import (
    butterworth_coefficients,
    butterworth_zero_lag,
    run_butterworth_cutoff_sweep,
)

FIG2_SNAPSHOT = (
    Path(__file__).resolve().parents[1] / "src" / "alpha_war" / "fig2_wscg_snapshot.json"
)
SHARE_TIME_S = 0.2151
SHARE_PERCENT = 86.04
TRUNCATION_S = 0.020
LOW_CUTOFF_HZ = 8.0
BLEED_CUTOFF_HZ = 30.0


def _study2() -> dict[str, object]:
    """Return the committed WSCG Figure 2 snapshot."""
    payload = json.loads(FIG2_SNAPSHOT.read_text(encoding="utf-8"))
    study2 = payload["study_2_couple_vs_sum_of_moments"]
    if not isinstance(study2, dict):
        raise TypeError("study_2_couple_vs_sum_of_moments must be an object")
    return study2


def _share_percent(study2: dict[str, object]) -> float:
    """Compute the ZTCF share at the annotated snapshot from the stored couple values."""
    snapshots = study2["snapshots"]
    if not isinstance(snapshots, list):
        raise TypeError("snapshots must be a list")
    snapshot = next(
        row
        for row in snapshots
        if isinstance(row, dict) and abs(float(row["time_s"]) - SHARE_TIME_S) < 1e-4
    )
    total = abs(float(snapshot["total_hand_couple_mid_nm"]))
    ztcf = abs(float(snapshot["ztcf_passive_couple_mid_nm"]))
    return 100.0 * ztcf / total


def _svg_width(svg: str) -> int:
    """Return the SVG width attribute."""
    match = re.search(r'width="(\d+)"', svg)
    if match is None:
        raise AssertionError("svg is missing a width")
    return int(match.group(1))


def test_zero_lag_filtfilt_keeps_an_impulse_centered() -> None:
    """A 2nd-order zero-lag Butterworth must not shift a centered impulse."""
    center = 200
    pulse = np.zeros(401)
    pulse[center] = 1.0
    zero_lag = butterworth_zero_lag(pulse, 20.0, 1000.0)
    assert int(np.argmax(zero_lag)) == center

    b_coeff, a_coeff = butterworth_coefficients(20.0, 1000.0)
    causal = lfilter(b_coeff, a_coeff, pulse)
    assert int(np.argmax(causal)) > center + 5
    assert len(a_coeff) == 3


def test_filter_sweep_states_order_truncation_and_bleed() -> None:
    """Order, zero-lag handling, the 4–100 Hz grid, and both experiments are reported."""
    sweep = run_butterworth_cutoff_sweep()
    assert sweep["filter_order_per_pass"] == 2
    assert sweep["effective_zero_lag_order"] == 4
    assert "filtfilt" in sweep["phase_handling"]
    assert sweep["truncation_before_contact_s"] >= TRUNCATION_S
    assert sweep["retained_end_time_s"] <= -TRUNCATION_S
    assert sweep["true_couple_at_impact_nm"] < -15.0

    rows = {row["cutoff_hz"]: row for row in sweep["rows"]}
    assert rows[4.0]["cutoff_hz"] == 4.0
    assert rows[100.0]["cutoff_hz"] == 100.0
    low = rows[LOW_CUTOFF_HZ]
    bleed = rows[BLEED_CUTOFF_HZ]
    assert low["clean_filtered_at_impact_nm"] > 0.0
    assert low["truncated_pre_contact_at_boundary_nm"] != pytest.approx(
        low["clean_filtered_at_impact_nm"]
    )
    assert bleed["clean_filtered_at_impact_nm"] < -14.0
    assert bleed["across_impact_filtered_at_impact_nm"] < (
        bleed["clean_filtered_at_impact_nm"] - 15.0
    )
    assert abs(bleed["pre_impact_collision_bleed_5ms_nm"]) > 1.0
    assert bleed["truncated_boundary_collision_bleed_nm"] == pytest.approx(0.0)


def test_fig4_panels_plot_truncation_and_label_the_bleed_band() -> None:
    """Panel (a) is the retained pre-impact couple; panel (b) labels its readout band."""
    sweep = run_butterworth_cutoff_sweep()
    svg = fig_filter_sweep(sweep)
    rows = {row["cutoff_hz"]: row for row in sweep["rows"]}
    truncated = rows[LOW_CUTOFF_HZ]["truncated_pre_contact_at_boundary_nm"]
    bled = rows[BLEED_CUTOFF_HZ]["across_impact_filtered_at_impact_nm"]

    assert "Panel (a)" in svg
    assert "Panel (b)" in svg
    assert "20 ms" in svg
    assert "filtfilt" in svg
    assert "4th-order" in svg
    assert "Plain-language takeaway:" in svg
    assert f"{truncated:.2f}" in svg
    assert f"{bled:.2f}" in svg
    assert "readout spread" in svg
    assert ">0</text>" in svg
    assert "4</text>" in svg or "4.00</text>" in svg
    assert "100</text>" in svg or "100.00</text>" in svg
    for x_pos in (float(match) for match in re.findall(r'<text[^>]*\bx="([0-9.]+)"', svg)):
        assert 0.0 <= x_pos < _svg_width(svg)


def test_fig2_share_and_bands_come_from_the_snapshot() -> None:
    """The share annotation and the polygons follow the snapshot, including its sigmas."""
    study2 = _study2()
    model = study2["error_propagation_model"]
    assert isinstance(model, dict)
    assert model["method"] == PROPAGATION_METHOD
    share = _share_percent(study2)
    assert share == pytest.approx(SHARE_PERCENT, abs=0.005)

    svg = fig_couple_timeseries(study2)
    assert f"{share:.2f}%" in svg
    assert "ZTCF" in svg
    assert "COM" in svg
    assert "<polygon" in svg
    assert "propagated" in svg
    assert "first_order_independent_per_axis_grip_force_perturbation" in svg
    assert "F_FSP" in svg
    assert "+CCW uncocking" in svg
    assert "Plain-language takeaway:" in svg
    assert ">0</text>" in svg
    for x_pos in (float(match) for match in re.findall(r'<text[^>]*\bx="([0-9.]+)"', svg)):
        assert 0.0 <= x_pos < _svg_width(svg)

    series = study2["wscg_fig2_timeseries"]
    assert isinstance(series, dict)
    widened = json.loads(json.dumps(study2))
    widened_series = widened["wscg_fig2_timeseries"]
    widened_series["total_hand_couple_sigma_nm"] = [
        value + 10.0 for value in widened_series["total_hand_couple_sigma_nm"]
    ]
    assert fig_couple_timeseries(widened) != svg

    relabeled = json.loads(json.dumps(study2))
    for row in relabeled["snapshots"]:
        if abs(float(row["time_s"]) - SHARE_TIME_S) < 1e-4:
            row["ztcf_passive_couple_mid_nm"] = float(row["ztcf_passive_couple_mid_nm"]) / 2.0
    revised = fig_couple_timeseries(relabeled)
    assert f"{share:.2f}%" not in revised
    assert f"{_share_percent(relabeled):.2f}%" in revised


def test_couple_sigma_grows_when_the_grip_lever_grows() -> None:
    """The stated per-axis force perturbation must widen the couple envelope with lever arm."""
    short = GripSample(
        lead_pos=np.zeros((3, 3)),
        trail_pos=np.tile([0.05, 0.0, 0.0], (3, 1)),
        lead_force=np.tile([0.0, 0.0, 100.0], (3, 1)),
        trail_force=np.zeros((3, 3)),
        lead_torque=np.zeros((3, 3)),
        trail_torque=np.zeros((3, 3)),
    )
    long = GripSample(
        lead_pos=short.lead_pos,
        trail_pos=np.tile([2.0, 0.0, 0.0], (3, 1)),
        lead_force=short.lead_force,
        trail_force=short.trail_force,
        lead_torque=short.lead_torque,
        trail_torque=short.trail_torque,
    )
    sigma_short = propagate_couple_sigma_nm(short)
    sigma_long = propagate_couple_sigma_nm(long)
    assert np.all(sigma_short >= ID_FREE_TORQUE_SIGMA_NM)
    assert float(np.mean(sigma_long)) > float(np.mean(sigma_short))
    with pytest.raises(ValueError, match="shape"):
        propagate_couple_sigma_nm(
            GripSample(
                lead_pos=np.zeros((2, 2)),
                trail_pos=short.trail_pos,
                lead_force=short.lead_force,
                trail_force=short.trail_force,
                lead_torque=short.lead_torque,
                trail_torque=short.trail_torque,
            )
        )
