"""Work-energy closure for frozen-reaction switches with a nonzero held force (#6342).

An honest rollout must close at the unchanged 1e-9 J gate wherever the switch falls and
however fine the grid is, while a record that disagrees with the held reaction must not.
"""

from __future__ import annotations

import dataclasses
from typing import Any

import numpy as np
import pytest

from src.affine_control.counterfactual_teaching_bundle import (
    build_teaching_bundle,
    load_teaching_bundle_settings,
)
from src.affine_control.rollout_ledger_conservation import (
    _WORK_ENERGY_TOL,
    EnergyConservationError,
    RolloutEnergyReport,
    _interval_weights,
    energy_closure_residuals_J,
    verify_rollout_ledger_conservation,
)
from src.affine_control.shaft_flex_counterfactuals import PlanarShaftFlexPlant

DEFAULTS = load_teaching_bundle_settings()
PLANT = DEFAULTS.plant
SPAN_S = 0.025
DT_S = 1.25e-4
Q0_RAD = (0.3, 0.1)
PRELOAD_J = 0.5 * PLANT.k_shaft_Nm_per_rad * (Q0_RAD[1] / 2.0) ** 2


def _bundle(
    switch_s: float,
    scale: float = 1.0,
    dt_s: float = DT_S,
    q0: tuple[float, float] = Q0_RAD,
    plant: PlanarShaftFlexPlant = PLANT,
) -> dict[str, Any]:
    """Build the #6335 baseline rollout through the gated builder."""
    return build_teaching_bundle(
        dataclasses.replace(
            DEFAULTS,
            plant=plant,
            q0_rad=q0,
            v0_rad_s=(-4.0 * scale, 1.0 * scale),
            tau_Nm=(2.0 * scale, -1.0 * scale),
            t_start_s=0.0,
            t_end_s=SPAN_S,
            dt_s=dt_s,
            initial_preload_J=PRELOAD_J,
            switch_time_s=switch_s,
            contact_convention="frozen_reaction",
        )
    )


def _assert_closes(
    bundle: dict[str, Any], plant: PlanarShaftFlexPlant = PLANT
) -> RolloutEnergyReport:
    """The reaction must do work, and the ledger must close at the declared gate."""
    assert np.any(np.asarray(bundle["P_ext"]) != 0.0)
    report = verify_rollout_ledger_conservation(bundle, plant=plant)
    assert _WORK_ENERGY_TOL == 1e-9
    assert report.max_energy_work_err_J <= _WORK_ENERGY_TOL
    return report


@pytest.mark.parametrize("scale", [0.0, 0.5, 1.0, 2.0])
@pytest.mark.parametrize("fraction", [0.0, 0.005, 0.01, 0.1, 0.25])
def test_honest_frozen_switch_closes(fraction: float, scale: float) -> None:
    _assert_closes(_bundle(fraction * SPAN_S, scale))


@pytest.mark.parametrize("dt_s", [2.5e-4, 1.25e-4, 6.25e-5, SPAN_S / 10000])
def test_midspan_switch_closes_under_refinement(dt_s: float) -> None:
    _assert_closes(_bundle(0.5 * SPAN_S, dt_s=dt_s))


@pytest.mark.parametrize("intervals_left", [1, 2, 3])
def test_switch_near_the_span_end_closes(intervals_left: int) -> None:
    """Too few samples follow the switch for a cubic window, yet the work is exact."""
    _assert_closes(_bundle(SPAN_S - intervals_left * DT_S, 0.0, q0=(-1.0, 0.1)))


@pytest.mark.parametrize("switch_sample", [0, 1, 2, 50, 198, 199])
def test_damped_switch_closes(switch_sample: int) -> None:
    """Engaging the reaction bends the shaft rate, so ``P_diss`` has a kink at the switch."""
    plant = dataclasses.replace(PLANT, d_shaft_Nm_s_per_rad=0.5)
    scale, q0 = (0.0, (-1.0, 0.1)) if switch_sample > 100 else (1.0, Q0_RAD)
    _assert_closes(_bundle(switch_sample * DT_S, scale, q0=q0, plant=plant), plant)


def test_interval_weights_do_not_depend_on_the_time_origin() -> None:
    step = SPAN_S / 10000
    nodes = step * np.arange(4, dtype=np.float64)
    expected = step * np.array([-1.0, 13.0, 13.0, -1.0]) / 24.0
    for origin in (0.0, SPAN_S, 1.0):
        shifted = origin + nodes
        weights = _interval_weights(shifted, float(shifted[1]), float(shifted[2]))
        np.testing.assert_allclose(weights, expected, rtol=1e-9)


def test_energy_closure_residuals_close_for_honest_frozen_switch() -> None:
    """The evidence series must recompute the held work, not quadrature it."""
    bundle = _bundle(0.5 * SPAN_S)
    residuals = np.asarray(energy_closure_residuals_J(bundle, plant=PLANT))
    assert residuals[0] == 0.0
    assert np.max(np.abs(residuals)) <= _WORK_ENERGY_TOL


def test_energy_closure_residuals_refuse_forged_held_power() -> None:
    """A forged ``P_ext`` is refused by the residuals API, not silently integrated."""
    bundle = _bundle(0.25 * SPAN_S)
    forged = np.asarray(bundle["P_ext"], dtype=np.float64) * (1.0 + 1e-6)
    bundle["P_ext"] = forged.tolist()
    with pytest.raises(EnergyConservationError, match="held reaction"):
        energy_closure_residuals_J(bundle, plant=PLANT)


@pytest.mark.parametrize("forgery", ["scaled", "before_switch", "late_switch"])
def test_forged_held_power_is_refused(forgery: str) -> None:
    """``E_dot`` follows each forged ``P_ext``, so only the held-work check can object."""
    bundle = _bundle(0.25 * SPAN_S)
    switch = int(np.flatnonzero(np.asarray(bundle["P_ext"]))[0])
    honest = np.asarray(bundle["P_ext"], dtype=np.float64)
    forged = honest.copy()
    if forgery == "scaled":
        forged *= 1.0 + 1e-6
    elif forgery == "before_switch":
        forged[switch - 1] = forged[switch]
    else:
        bundle["switch_time_s"] = bundle["t"][switch + 1]
    bundle["P_ext"] = forged.tolist()
    bundle["E_dot"] = (np.asarray(bundle["E_dot"]) + (forged - honest)).tolist()
    with pytest.raises(EnergyConservationError, match="held reaction"):
        verify_rollout_ledger_conservation(bundle, plant=PLANT)
