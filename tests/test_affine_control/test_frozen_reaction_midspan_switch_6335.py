"""A frozen-reaction switch strictly inside the span must close when its force is nonzero (#6335).

The held wall reaction is recorded through ``P_ext``, which jumps from zero at the
switch sample; ``contact_force_N`` stays zero under ``frozen_reaction`` by contract.
"""

from __future__ import annotations

import copy
import dataclasses
from collections.abc import Callable
from typing import Any

import numpy as np
import pytest

from src.affine_control.counterfactual_teaching_bundle import (
    TeachingBundleSettings,
    build_teaching_bundle,
    load_teaching_bundle_settings,
)
from src.affine_control.rollout_ledger_conservation import (
    _WORK_ENERGY_TOL,
    EnergyConservationError,
    RolloutContractError,
    verify_rollout_ledger_conservation,
)
from src.affine_control.shaft_flex_counterfactuals import _preload_angle

Payload = dict[str, Any]
Pair = tuple[float, float]

DEFAULTS = load_teaching_bundle_settings()
MIDSPAN_SWITCH_S = 0.0025
REST: Pair = (0.0, 0.0)
SMALL_TORQUE: Pair = (2.0, -1.0)
LARGE_TORQUE: Pair = (20.0, 10.0)
# The builder's preload gate admits two shaft start angles: zero, and twice the preload angle.
STRAIGHT = 0.0
FLEXED = 2.0 * _preload_angle(DEFAULTS.plant, DEFAULTS.initial_preload_J)


def _settings(
    switch_time_s: float,
    hub: float = -1.0,
    shaft: float = STRAIGHT,
    v0: Pair = REST,
    tau: Pair = SMALL_TORQUE,
    damping: float = DEFAULTS.plant.d_shaft_Nm_s_per_rad,
) -> TeachingBundleSettings:
    """By default a start from rest whose wall multiplier at the switch is positive."""
    return dataclasses.replace(
        DEFAULTS,
        plant=dataclasses.replace(DEFAULTS.plant, d_shaft_Nm_s_per_rad=damping),
        q0_rad=(hub, shaft),
        v0_rad_s=v0,
        tau_Nm=tau,
        switch_time_s=switch_time_s,
        contact_convention="frozen_reaction",
    )


def _assert_closes_with_held_force(settings: TeachingBundleSettings) -> Payload:
    """Build through the gated builder, then check the held force and the energy closure."""
    bundle: Payload = build_teaching_bundle(settings)
    times, held_power = np.asarray(bundle["t"]), np.asarray(bundle["P_ext"])
    before = times < settings.switch_time_s - 0.5 * settings.dt_s
    assert np.all(held_power[before] == 0.0)
    assert np.any(held_power[~before] != 0.0), "the held reaction must do work"
    assert not np.any(bundle["contact_force_N"])
    report = verify_rollout_ledger_conservation(bundle, plant=settings.plant)
    assert report.max_energy_work_err_J <= _WORK_ENERGY_TOL
    return bundle


def test_midspan_frozen_switch_with_nonzero_held_force_closes() -> None:
    """The tip reverses after the switch, so the held power also passes through zero."""
    settings = _settings(MIDSPAN_SWITCH_S)
    assert settings.t_start_s < settings.switch_time_s < settings.t_end_s
    held_power = np.asarray(_assert_closes_with_held_force(settings)["P_ext"])
    assert held_power.min() < 0.0 < held_power.max()


def test_same_state_switched_at_the_first_sample_closes() -> None:
    """Control: no jump inside the span, and a held power of exactly zero at the switch."""
    bundle = _assert_closes_with_held_force(_settings(DEFAULTS.t_start_s))
    assert bundle["P_ext"][0] == 0.0


@pytest.mark.parametrize(
    "settings",
    [
        pytest.param(_settings(0.0, v0=(-4.0, 1.0), tau=LARGE_TORQUE), id="fast-at-start"),
        pytest.param(_settings(DEFAULTS.dt_s), id="first-interval"),
        pytest.param(_settings(MIDSPAN_SWITCH_S, v0=(4.0, -1.0)), id="fast-forward"),
        pytest.param(_settings(MIDSPAN_SWITCH_S, 0.3, FLEXED), id="flexed-reversing"),
        pytest.param(_settings(0.0125, 0.3, FLEXED, (-4.0, 1.0)), id="mid-span"),
        pytest.param(_settings(0.02, -1.0, FLEXED, (4.0, -1.0), LARGE_TORQUE), id="late"),
        pytest.param(_settings(DEFAULTS.t_end_s - DEFAULTS.dt_s, shaft=FLEXED), id="last-interval"),
        pytest.param(_settings(MIDSPAN_SWITCH_S, damping=0.05), id="damped"),
    ],
)
def test_honest_frozen_switches_close(settings: TeachingBundleSettings) -> None:
    _assert_closes_with_held_force(settings)


def test_switch_at_the_last_sample_holds_nothing() -> None:
    """No interval follows the switch, so the kernel never engages the reaction."""
    settings = _settings(DEFAULTS.t_end_s)
    bundle = build_teaching_bundle(settings)
    assert not np.any(bundle["P_ext"])
    verify_rollout_ledger_conservation(bundle, plant=settings.plant)


def _forge_held_power(change: Callable[[np.ndarray, int], None]) -> Callable[[Payload, int], None]:
    """Edit ``P_ext`` and carry the edit into ``E_dot`` so the power-rate check cannot see it."""

    def forge(payload: Payload, switch: int) -> None:
        honest = np.asarray(payload["P_ext"])
        forged = honest.copy()
        change(forged, switch)
        payload["P_ext"] = forged.tolist()
        payload["E_dot"] = (np.asarray(payload["E_dot"]) + (forged - honest)).tolist()

    return forge


def _scale(power: np.ndarray, _switch: int) -> None:
    power *= 1.001


def _erase(power: np.ndarray, _switch: int) -> None:
    power[:] = 0.0


def _before_switch(power: np.ndarray, switch: int) -> None:
    power[switch - 1] = power[switch]


def _shift_switch(samples: int) -> Callable[[Payload, int], None]:
    def forge(payload: Payload, switch: int) -> None:
        payload["switch_time_s"] = payload["t"][switch + samples]

    return forge


def _edit_energy(payload: Payload, switch: int) -> None:
    payload["E_mech"][switch + 5] += 1e-6


@pytest.mark.parametrize(
    ("forge", "message"),
    [
        pytest.param(_forge_held_power(_scale), "held reaction", id="scaled"),
        pytest.param(_forge_held_power(_erase), "held reaction", id="erased"),
        pytest.param(_forge_held_power(_before_switch), "held reaction", id="before-switch"),
        pytest.param(_shift_switch(1), "held reaction", id="switch-late"),
        pytest.param(_shift_switch(-1), "held reaction", id="switch-early"),
        pytest.param(_edit_energy, "work-energy", id="energy"),
    ],
)
def test_forged_held_reaction_is_refused(
    forge: Callable[[Payload, int], None], message: str
) -> None:
    settings = _settings(MIDSPAN_SWITCH_S)
    payload = copy.deepcopy(build_teaching_bundle(settings))
    forge(payload, int(np.argmin(np.abs(np.asarray(payload["t"]) - MIDSPAN_SWITCH_S))))
    with pytest.raises(EnergyConservationError, match=message):
        verify_rollout_ledger_conservation(payload, plant=settings.plant)


@pytest.mark.parametrize("switch_time_s", [DEFAULTS.t_start_s, MIDSPAN_SWITCH_S])
def test_held_reaction_without_a_plant_is_refused(switch_time_s: float) -> None:
    """The held multiplier cannot be rebuilt from the payload alone, so nothing is estimated."""
    payload = _assert_closes_with_held_force(_settings(switch_time_s))
    with pytest.raises(RolloutContractError, match="plant is required to verify a held frozen"):
        verify_rollout_ledger_conservation(payload)

    payload["E_dot"][3] += 1e-9
    with pytest.raises(EnergyConservationError, match="power-rate"):
        verify_rollout_ledger_conservation(payload)
    payload["P_ext"][3] = float("nan")
    with pytest.raises(RolloutContractError, match="P_ext must be finite"):
        verify_rollout_ledger_conservation(payload)


@pytest.mark.parametrize("convention", ["frozen_reaction", "resolved_contact"])
def test_bundles_without_a_held_reaction_need_no_plant(convention: Any) -> None:
    """The shipped start state never presses on the wall, so the plantless path still runs."""
    settings = dataclasses.replace(
        DEFAULTS, switch_time_s=MIDSPAN_SWITCH_S, contact_convention=convention
    )
    bundle = build_teaching_bundle(settings)
    assert not np.any(bundle["P_ext"])
    report = verify_rollout_ledger_conservation(bundle)
    assert report.max_energy_work_err_J <= _WORK_ENERGY_TOL
