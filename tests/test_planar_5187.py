"""Smoke tests for planar triple-pendulum #5187 pipeline ( AffineDrift #5187)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

from src.affine_control.planar_5187 import (
    Planar5187Config,
    build_nominal_bundle,
    propagate_phi,
    run_planar_5187_pipeline,
)

_RESULTS_JSON = (
    Path(__file__).resolve().parent.parent
    / "articles"
    / "swing-robust-funnels-figures"
    / "planar-5187-results.json"
)


def test_planar_5187_pipeline_runs_and_finishes() -> None:
    cfg = Planar5187Config(dt_s=0.01, monte_carlo_samples=4)
    result = run_planar_5187_pipeline(cfg)
    assert np.isfinite(result.mc["rho_monte_carlo"])
    assert result.mc["n_samples"] == 4
    assert result.mc["sigma_max_phi_event"] > 0.0


def test_ftle_is_growth_over_the_window_from_the_first_sample() -> None:
    """FTLE(T) = ln sigma_max(Phi(t0+T, t0)) / T, the definition the article states.

    Dividing by the integration step instead reports the instantaneous rate and
    inflates the headline number by 1/dt, which is 400x at the committed dt.
    """
    bundle = build_nominal_bundle(Planar5187Config(dt_s=0.01, monte_carlo_samples=4))
    t0 = float(bundle.times_s[0])
    slices = propagate_phi(bundle, 1.0e-5)
    assert slices[0].ftle_s_inv == 0.0
    for current in slices[1:]:
        expected = math.log(current.sigma_max) / (float(current.time_s) - t0)
        assert current.ftle_s_inv == pytest.approx(expected, rel=1.0e-12, abs=1.0e-12)


def test_committed_ftle_agrees_with_the_committed_sigma_and_window() -> None:
    """The published artifact must be self-consistent, not merely plausible."""
    mc = json.loads(_RESULTS_JSON.read_text(encoding="utf-8"))["mc"]
    expected = math.log(mc["sigma_max_at_impact"]) / mc["ftle_window_s"]
    assert mc["ftle_at_impact_per_s"] == pytest.approx(expected, rel=1.0e-9)
    # Dividing by the step instead of the window reports ~1/dt larger; at the committed
    # dt = 2.5 ms that is 1042 / s, far above any rate this model can produce.
    assert mc["ftle_at_impact_per_s"] < 100.0


def test_pre_impact_sigma_max_occurs_before_impact() -> None:
    """The peak supporting a pre-impact claim must occur no later than impact."""
    result = run_planar_5187_pipeline(Planar5187Config(dt_s=0.01, monte_carlo_samples=4))
    pre_slices = [s for s in result.slices if s.time_s <= result.impact.time_s]
    expected_peak = max(pre_slices, key=lambda s: s.sigma_max)

    assert result.mc["sigma_max_pre_impact_time_s"] <= result.impact.time_s
    assert result.mc["sigma_max_pre_impact"] == pytest.approx(expected_peak.sigma_max, rel=1.0e-12)
    assert result.mc["sigma_max_pre_impact_time_s"] == pytest.approx(
        expected_peak.time_s, rel=1.0e-12, abs=1.0e-12
    )


def test_committed_pre_impact_peak_is_before_impact() -> None:
    """Committed pre-impact peak (~17.8 at 0.060 s) must be separated from post-impact global max."""
    mc = json.loads(_RESULTS_JSON.read_text(encoding="utf-8"))["mc"]
    assert mc["sigma_max_pre_impact_time_s"] <= mc["impact_time_s"]
    assert mc["sigma_max_pre_impact"] == pytest.approx(17.815, rel=1.0e-3)
    assert mc["sigma_max_pre_impact_time_s"] == pytest.approx(0.060, abs=1.0e-9)
    assert mc["sigma_max_global_time_s"] > mc["impact_time_s"]
    assert mc["sigma_max_global"] > mc["sigma_max_pre_impact"]


def test_composed_event_vs_fixed_time_sensitivities_include_phi() -> None:
    """Event-vs-fixed comparison must compose J_event with Phi_e and Phi at the same instant."""
    from scripts.build_swing_robust_funnels_figures import _results_dict

    result = run_planar_5187_pipeline(Planar5187Config(dt_s=0.01, monte_carlo_samples=4))
    expected_event = result.j_event @ result.phi_nominal_to_event
    expected_fixed = result.j_event @ result.phi_nominal_to_impact

    assert np.allclose(
        result.composed_event_sensitivity, expected_event, rtol=1.0e-12, atol=1.0e-12
    )
    assert np.allclose(
        result.composed_fixed_time_sensitivity, expected_fixed, rtol=1.0e-12, atol=1.0e-12
    )
    payload = _results_dict(result)
    norms = payload["composed_sensitivity_norms"]
    assert isinstance(norms, dict)
    assert norms["event_speed"] == pytest.approx(float(np.linalg.norm(expected_event[0])))
    assert norms["event_path"] == pytest.approx(float(np.linalg.norm(expected_event[1])))
    assert norms["fixed_time_speed"] == pytest.approx(float(np.linalg.norm(expected_fixed[0])))
    assert norms["fixed_time_path"] == pytest.approx(float(np.linalg.norm(expected_fixed[1])))


def test_committed_composed_sensitivity_norms_reflect_event_map_correction() -> None:
    """Committed composed norms must match J_event @ Phi_e vs J_event @ Phi, not raw local J."""
    payload = json.loads(_RESULTS_JSON.read_text(encoding="utf-8"))
    norms = payload["composed_sensitivity_norms"]
    assert norms["event_speed"] == pytest.approx(6.75205, rel=1.0e-3)
    assert norms["event_path"] == pytest.approx(0.06533, rel=1.0e-2)
    assert norms["fixed_time_speed"] == pytest.approx(6.30404, rel=1.0e-3)
    assert norms["fixed_time_path"] == pytest.approx(1.01941, rel=1.0e-3)
    assert norms["event_path"] < 0.2 * norms["fixed_time_path"]
