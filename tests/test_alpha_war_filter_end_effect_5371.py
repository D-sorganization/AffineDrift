"""Alpha War Figure 4 names the record-end artifact instead of blaming the couple (#5371).

Audit finding AD-A-09: panel (a) read the last sample of a truncated record, where
missing later data dominates, and compared it with a different instant.
"""

from __future__ import annotations

import math
from typing import Any
from xml.etree.ElementTree import Element

import numpy as np
import pytest
from defusedxml import ElementTree as ET
from scipy.signal import freqz

from src.alpha_war import filter_sweep
from src.alpha_war.figures import fig_filter_sweep

SVG = "{http://www.w3.org/2000/svg}"
NEAR_TRUTH_NM = 5.0


@pytest.fixture(scope="module")
def sweep() -> dict[str, Any]:
    """One full cutoff sweep."""
    return filter_sweep.run_butterworth_cutoff_sweep()


@pytest.fixture(scope="module")
def texts(sweep: dict[str, Any]) -> list[str]:
    """Every visible text run in Figure 4."""
    root: Element = ET.fromstring(fig_filter_sweep(sweep))
    return [node.text or "" for node in root.iter(f"{SVG}text")]


def _row(sweep: dict[str, Any], cutoff_hz: float) -> dict[str, float]:
    """The sweep row at one design cutoff."""
    return next(row for row in sweep["rows"] if row["cutoff_hz"] == cutoff_hz)


def test_double_gradient_is_exact_for_a_quadratic(monkeypatch: pytest.MonkeyPatch) -> None:
    """The derivative adds no edge error of its own, including at the last sample."""
    monkeypatch.setattr(filter_sweep, "butterworth_zero_lag", lambda signal, *_: signal)
    dt = 1.0 / filter_sweep.SAMPLE_RATE_HZ
    theta = 1.5 * (np.arange(64) * dt) ** 2
    couple = filter_sweep._filtered_couple(theta, 10.0, dt)
    assert couple / filter_sweep.INERTIA_KG_M2 == pytest.approx(3.0, abs=1e-6)


def test_later_data_restores_the_boundary_couple(sweep: dict[str, Any]) -> None:
    """Same sample, same cutoff: only the record that stops there misses the truth."""
    row = _row(sweep, 30.0)
    truth = sweep["true_couple_at_boundary_nm"]
    assert truth == pytest.approx(5.883, abs=0.001)
    assert abs(row["full_record_at_boundary_nm"] - truth) < NEAR_TRUTH_NM
    assert abs(row["truncated_pre_contact_at_boundary_nm"] - truth) > 10.0 * NEAR_TRUTH_NM


def test_effective_cutoff_is_the_two_pass_half_power_point(sweep: dict[str, Any]) -> None:
    """Two passes lower the -3 dB point below the per-pass design cutoff."""
    for row in sweep["rows"]:
        coefficients = filter_sweep.butterworth_coefficients(
            row["cutoff_hz"], filter_sweep.SAMPLE_RATE_HZ
        )
        _, response = freqz(
            *coefficients, worN=[row["effective_cutoff_hz"]], fs=filter_sweep.SAMPLE_RATE_HZ
        )
        assert 40.0 * math.log10(abs(response[0])) == pytest.approx(-3.01, abs=0.01)


def test_panel_a_callout_compares_one_instant(sweep: dict[str, Any], texts: list[str]) -> None:
    """The callout reports cut, full, and true values at the boundary, not at impact."""
    row = _row(sweep, 8.0)
    callout = next(text for text in texts if text.startswith("8 Hz at t = -21 ms"))
    for value in (
        row["truncated_pre_contact_at_boundary_nm"],
        row["full_record_at_boundary_nm"],
        sweep["true_couple_at_boundary_nm"],
    ):
        assert f"{value:+.2f}" in callout
    assert not any(f"{row['clean_filtered_at_impact_nm']:+.2f}" in text for text in texts)


def test_figure_names_the_end_effect_and_the_design_cutoff(texts: list[str]) -> None:
    """The panel title, takeaway, and frequency axes say what is being shown."""
    assert any(text.startswith("Panel (a)") and "end effect" in text.lower() for text in texts)
    assert any("Plain-language takeaway:" in text and "end" in text for text in texts)
    assert sum("Per-pass design cutoff" in text for text in texts) == 2
