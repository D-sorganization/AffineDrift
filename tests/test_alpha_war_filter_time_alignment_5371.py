"""Alpha War Figure 4 recovers the synthetic couple at its own time stamps (#5371).

Two forward sums built the synthetic angle, so differentiating it twice returned the
couple one sample early. That offset looked like filter error in the full-record curve.
"""

from __future__ import annotations

import numpy as np
import pytest

from src.alpha_war import filter_sweep

INTERIOR = slice(4, -4)


def _identity_filter(monkeypatch: pytest.MonkeyPatch) -> None:
    """Leave only integration and differentiation in the recovery."""
    monkeypatch.setattr(filter_sweep, "butterworth_zero_lag", lambda signal, *_: signal)


def test_unfiltered_recovery_has_no_time_offset(monkeypatch: pytest.MonkeyPatch) -> None:
    """Without filtering, the recovered couple matches the prescribed one in place."""
    _identity_filter(monkeypatch)
    time_s, dt, impact = filter_sweep._time_base()
    theta, _, truth = filter_sweep._angles(time_s, dt, impact)
    recovered = filter_sweep._filtered_couple(theta, 100.0, dt)
    slope = np.gradient(truth, dt)[INTERIOR]
    residual = (recovered - truth)[INTERIOR]
    offset_samples = float(slope @ residual / (slope @ slope)) / dt
    assert offset_samples == pytest.approx(0.0, abs=0.01)


def test_collision_impulse_is_centred_on_impact(monkeypatch: pytest.MonkeyPatch) -> None:
    """The collision couple is centred at t = 0 and carries the stated impulse."""
    _identity_filter(monkeypatch)
    time_s, dt, impact = filter_sweep._time_base()
    clean, hit, _ = filter_sweep._angles(time_s, dt, impact)
    pulse = filter_sweep._filtered_couple(hit - clean, 100.0, dt)
    assert float(pulse @ time_s / pulse.sum()) == pytest.approx(0.0, abs=1e-6)
    impulse = float(pulse.sum() * dt / filter_sweep.INERTIA_KG_M2)
    assert impulse == pytest.approx(-filter_sweep.IMPACT_IMPULSE_RAD_S, rel=1e-6)


def test_full_record_converges_to_the_true_couple() -> None:
    """At 100 Hz the filter barely touches the couple, so both instants match the truth."""
    sweep = filter_sweep.run_butterworth_cutoff_sweep()
    row = next(row for row in sweep["rows"] if row["cutoff_hz"] == 100.0)
    for value, truth in (
        ("full_record_at_boundary_nm", "true_couple_at_boundary_nm"),
        ("clean_filtered_at_impact_nm", "true_couple_at_impact_nm"),
    ):
        assert row[value] == pytest.approx(sweep[truth], abs=0.25)
