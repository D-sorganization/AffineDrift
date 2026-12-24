"""A frozen-reaction switch strictly inside the span must close when its force is nonzero (#6335).

The held wall reaction is recorded through ``P_ext``, which jumps from zero at the
switch sample; ``contact_force_N`` stays zero under ``frozen_reaction`` by contract.
"""

from __future__ import annotations

import dataclasses
from typing import Any

import numpy as np

from src.affine_control.counterfactual_teaching_bundle import (
    TeachingBundleSettings,
    build_teaching_bundle,
    load_teaching_bundle_settings,
)
from src.affine_control.rollout_ledger_conservation import (
    _WORK_ENERGY_TOL,
    verify_rollout_ledger_conservation,
)

MIDSPAN_SWITCH_S = 0.0025


def _settings(switch_time_s: float) -> TeachingBundleSettings:
    """A start state from rest whose wall multiplier at the switch is positive."""
    return dataclasses.replace(
        load_teaching_bundle_settings(),
        q0_rad=(-1.0, 0.1),
        v0_rad_s=(0.0, 0.0),
        tau_Nm=(2.0, -1.0),
        switch_time_s=switch_time_s,
        contact_convention="frozen_reaction",
    )


def _assert_closes_with_held_force(settings: TeachingBundleSettings) -> None:
    """Build through the gated builder, then check the held force and the energy closure."""
    bundle: dict[str, Any] = build_teaching_bundle(settings)
    times, held_power = np.asarray(bundle["t"]), np.asarray(bundle["P_ext"])
    before = times < settings.switch_time_s - 0.5 * settings.dt_s
    assert np.all(held_power[before] == 0.0)
    assert np.any(held_power[~before] != 0.0), "the held reaction must do work"
    assert not np.any(bundle["contact_force_N"])
    report = verify_rollout_ledger_conservation(bundle, plant=settings.plant)
    assert report.max_energy_work_err_J <= _WORK_ENERGY_TOL


def test_midspan_frozen_switch_with_nonzero_held_force_closes() -> None:
    """The kernel's own rollout is honest, so the builder's ledger gate must accept it."""
    settings = _settings(MIDSPAN_SWITCH_S)
    assert settings.t_start_s < settings.switch_time_s < settings.t_end_s
    _assert_closes_with_held_force(settings)


def test_same_state_switched_at_the_first_sample_closes() -> None:
    """Control: with no jump inside the span the same state and torque close."""
    _assert_closes_with_held_force(_settings(load_teaching_bundle_settings().t_start_s))
