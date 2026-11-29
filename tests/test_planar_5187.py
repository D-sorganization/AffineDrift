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
