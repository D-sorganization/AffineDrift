"""Failing-first WP-2b impulse-ledger tests for AffineDrift#5911 (owner 2026-12-20).

Contracts under test: ``control_hold: "zero_order"`` declared in the bundle (never
inferred), a cumulative ``W_impulse_J`` channel per contact episode rebuilt from the
recorded ``contact_force_N`` history by an independent verifier, and the 1e-9 J
work-energy closure across impacts, frozen-reaction switches and joint torques.
The tolerance stays 1e-9 J; loosening it is out of scope.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from src.affine_control import shaft_flex_counterfactuals as kernel
from src.affine_control.counterfactual_bundle_v2 import (
    CounterfactualBundleSchemaError,
    validate_counterfactual_bundle,
)
from src.affine_control.counterfactual_teaching_bundle import (
    TEACHING_BUNDLE_SETTINGS_PATH,
    build_teaching_bundle,
    load_teaching_bundle_settings,
)
from src.affine_control.rollout_ledger_conservation import (
    EnergyConservationError,
    RolloutContractError,
    cumulative_per_episode,
    verify_rollout_ledger_conservation,
)
from src.affine_control.shaft_flex_counterfactuals import (
    PlanarShaftFlexPlant,
    integrate_counterfactual_rollout,
)

Payload = dict[str, Any]

PLANT = PlanarShaftFlexPlant(
    m_hub_kg=2.0,
    l_hub_m=0.4,
    m_club_kg=0.31,
    l_club_m=0.65,
    k_shaft_Nm_per_rad=120.0,
    d_shaft_Nm_s_per_rad=0.0,
    g_scalar_m_s2=9.80665,
)


def _bundle(
    tmp_path: Path,
    convention: str,
    switch_time_s: float,
    tau: tuple[float, float],
    v0: tuple[float, float],
) -> Payload:
    """A gated teaching bundle for one acceptance trajectory, built via the builder."""
    raw: dict[str, object] = json.loads(TEACHING_BUNDLE_SETTINGS_PATH.read_text(encoding="utf-8"))
    raw.update(
        {
            "contact_convention": convention,
            "switch_time_s": switch_time_s,
            "tau_Nm": list(tau),
            "v0_rad_s": list(v0),
        }
    )
    path = tmp_path / f"settings-{convention}-{switch_time_s}.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    bundle: Payload = build_teaching_bundle(load_teaching_bundle_settings(path))
    return bundle


def _impacting_bundle(tmp_path: Path) -> Payload:
    """Wall capture with joint torque, started from the committed settings' ``q0_rad``."""
    return _bundle(tmp_path, "resolved_contact", 0.0025, (2.0, -1.0), (-4.0, 1.0))


def _kernel_rollout(tau: tuple[float, float]):
    return integrate_counterfactual_rollout(
        plant=PLANT,
        q0=np.asarray([0.3, 0.02]),
        v0=np.asarray([-4.0, 1.0]),
        tau_fn=lambda _t, _q, _v: np.asarray(tau),
        t_span=(0.0, 0.025),
        dt=0.000125,
        initial_preload_J=0.9,
        switch_time_s=0.0025,
        contact_convention="resolved_contact",
    )


def test_kernel_records_contact_force_and_event_work() -> None:
    """The wall capture delivers a recorded force spike and its removed work."""
    rollout = _kernel_rollout((2.0, -1.0))
    force = np.asarray(rollout["contact_force_N"], dtype=np.float64)
    work = np.asarray(rollout["contact_event_work_J"], dtype=np.float64)
    assert force.ndim == 1 and len(force) == len(np.asarray(rollout["t"]))
    assert float(np.max(force)) > 1.0e3
    assert float(np.sum(work)) == pytest.approx(0.4272, abs=2e-4)
    assert np.all(work[force == 0.0] == 0.0)


def test_capture_bundle_declares_channels(tmp_path: Path) -> None:
    """A teaching bundle states its zero-order control hold and impulse channels."""
    bundle = _impacting_bundle(tmp_path)
    assert bundle["control_hold"] == "zero_order"
    assert float(np.max(np.asarray(bundle["contact_force_N"], dtype=np.float64))) > 1.0e3
    work = np.asarray(bundle["W_impulse_J"], dtype=np.float64)
    # 0.5 v_n^2 / (J M^-1 J^T) at the wall: 0.4301 J from the settings' zero shaft angle
    # (the direct kernel test above starts at 0.02 rad and removes 0.4272 J).
    assert float(np.max(work)) == pytest.approx(0.4301, abs=2e-4)
    validate_counterfactual_bundle(bundle)


def test_impact_bundle_closes_at_nanojoule_with_plant(tmp_path: Path) -> None:
    """INV-5911-E2 (owner 2026-12-20): the 1e-9 J check closes across an impact."""
    bundle = _impacting_bundle(tmp_path)
    report = verify_rollout_ledger_conservation(bundle, plant=PLANT)
    assert report.max_energy_work_err_J <= 1e-9
    assert report.max_impulse_work_err_J <= 1e-9


def test_frozen_reaction_switch_with_torque_closes(tmp_path: Path) -> None:
    """The held frozen-reaction switch power is exact under the zero-order recompute.

    This early-switch neighbour (0.0025 s) closes; the #6335 mid-span rejection with a
    nonzero held force is a distinct, now-reproduced case pinned in
    ``test_midspan_switch_rejection_6335.py``, with the verifier fix tracked on #6342.
    """
    bundle = _bundle(tmp_path, "frozen_reaction", 0.0025, (2.0, -1.0), (-4.0, 1.0))
    report = verify_rollout_ledger_conservation(bundle, plant=PLANT)
    assert report.max_energy_work_err_J <= 1e-9


def test_control_hold_is_declared_not_inferred(tmp_path: Path) -> None:
    """A bundle may not omit or vary the zero-order hold declaration."""
    for mutate in (
        lambda p: p.pop("control_hold"),
        lambda p: p.update(control_hold="first_order"),
        lambda p: p.update(control_hold=True),
    ):
        payload = _impacting_bundle(tmp_path)
        mutate(payload)
        with pytest.raises(RolloutContractError, match="control_hold"):
            verify_rollout_ledger_conservation(payload, plant=PLANT)


def test_missing_control_hold_and_channels_fail_schema(tmp_path: Path) -> None:
    """The JSON Schema gate demands the declared hold and both impulse channels."""
    for mutate in (
        lambda p: p.pop("control_hold"),
        lambda p: p.pop("contact_force_N"),
        lambda p: p.pop("W_impulse_J"),
    ):
        payload = _impacting_bundle(tmp_path)
        mutate(payload)
        with pytest.raises(CounterfactualBundleSchemaError):
            validate_counterfactual_bundle(payload)


def test_zero_order_recompute_rejects_forged_records(tmp_path: Path) -> None:
    """Forging the declared work or the force history is rejected at 1e-9 J."""
    forged_work = _impacting_bundle(tmp_path)
    forged_work["W_impulse_J"] = (
        np.asarray(forged_work["W_impulse_J"], dtype=np.float64) * (1.0 + 1e-6)
    ).tolist()
    with pytest.raises(EnergyConservationError, match="impulse"):
        verify_rollout_ledger_conservation(forged_work, plant=PLANT)

    forged_force = _impacting_bundle(tmp_path)
    forged_force["contact_force_N"] = (
        np.asarray(forged_force["contact_force_N"], dtype=np.float64) * 1.001
    ).tolist()
    with pytest.raises(EnergyConservationError, match="impulse"):
        verify_rollout_ledger_conservation(forged_force, plant=PLANT)

    no_plant = _impacting_bundle(tmp_path)
    with pytest.raises(RolloutContractError, match="plant"):
        verify_rollout_ledger_conservation(no_plant)


def test_impulse_channel_is_cumulative_per_contact_episode(tmp_path: Path) -> None:
    """W_impulse_J accumulates inside each force run and is zero outside one."""
    bundle = _impacting_bundle(tmp_path)
    force = np.asarray(bundle["contact_force_N"], dtype=np.float64)
    work = np.asarray(bundle["W_impulse_J"], dtype=np.float64)
    assert float(work[0]) == 0.0
    inside = force > 0.0
    assert bool(np.any(inside))
    assert np.all(work[inside] > 0.0)
    assert np.all(work[~inside] == 0.0)
    runs = np.flatnonzero(np.diff(np.concatenate(([0.0], inside.astype(np.float64), [0.0]))))
    for start, stop in zip(runs[::2], runs[1::2], strict=True):
        assert bool(np.all(np.diff(work[start:stop]) >= 0.0))


def _forge_event(payload: Payload, row: int, force_N: float) -> None:
    """Record a force at *row* with a self-consistent ``W_impulse_J`` history."""
    times = np.asarray(payload["t"], dtype=np.float64)
    q = np.asarray(payload["q"], dtype=np.float64)
    force = np.asarray(payload["contact_force_N"], dtype=np.float64)
    force[row] = force_N
    dt = np.concatenate(([times[1] - times[0]], np.diff(times)))
    work = 0.5 * (force * dt) ** 2 * kernel.normal_compliances(PLANT, q)
    payload["contact_force_N"] = force.tolist()
    payload["W_impulse_J"] = cumulative_per_episode(force, work).tolist()


def test_second_episode_resets_the_cumulative_work() -> None:
    """The cumulative channel restarts when a contact episode ends."""
    force = np.asarray([0.0, 5.0, 0.0, 4.0, 3.0, 0.0])
    work = np.asarray([0.0, 2.0, 0.0, 0.5, 0.25, 0.0])
    assert cumulative_per_episode(force, work).tolist() == [0.0, 2.0, 0.0, 0.5, 0.75, 0.0]


@pytest.mark.parametrize(
    ("convention", "row", "pattern"),
    [
        ("frozen_reaction", 60, "resolved_contact"),
        ("resolved_contact", 10, "before the wall"),
        ("resolved_contact", 150, "does not replay|does not close"),
    ],
)
def test_self_consistent_fake_event_is_rejected(
    tmp_path: Path, convention: str, row: int, pattern: str
) -> None:
    """A matching force/work pair with no capture behind it does not verify."""
    bundle = _bundle(tmp_path, convention, 0.0025, (2.0, -1.0), (-4.0, 1.0))
    _forge_event(bundle, row, 5000.0)
    with pytest.raises(EnergyConservationError, match=pattern):
        verify_rollout_ledger_conservation(bundle, plant=PLANT)


def test_self_consistent_rescaled_event_is_rejected(tmp_path: Path) -> None:
    """Rescaling a real capture force and its work together does not verify."""
    bundle = _impacting_bundle(tmp_path)
    force = np.asarray(bundle["contact_force_N"], dtype=np.float64)
    row = int(np.argmax(force))
    _forge_event(bundle, row, float(force[row]) * 1.001)
    with pytest.raises(EnergyConservationError, match="does not close"):
        verify_rollout_ledger_conservation(bundle, plant=PLANT)


def test_energy_jump_at_an_event_is_rejected(tmp_path: Path) -> None:
    """``E_mech`` cannot shift across the interval the quadrature skips."""
    bundle = _impacting_bundle(tmp_path)
    row = int(np.argmax(np.asarray(bundle["contact_force_N"], dtype=np.float64)))
    energy = np.asarray(bundle["E_mech"], dtype=np.float64)
    energy[row:] += 0.1
    bundle["E_mech"] = energy.tolist()
    with pytest.raises(EnergyConservationError, match="does not close"):
        verify_rollout_ledger_conservation(bundle, plant=PLANT)


def test_lossless_bundle_refuses_a_recorded_event(tmp_path: Path) -> None:
    """A lossless claim cannot carry an impulse capture."""
    bundle = _bundle(tmp_path, "resolved_contact", 0.0025, (0.0, 0.0), (-4.0, 1.0))
    assert float(np.max(np.asarray(bundle["contact_force_N"]))) > 0.0
    bundle["lossless"] = True
    with pytest.raises(EnergyConservationError, match="lossless bundle"):
        verify_rollout_ledger_conservation(bundle, plant=PLANT)


@pytest.mark.parametrize(
    ("field", "value", "pattern"),
    [
        ("contact_force_N", "hostile", "numeric data"),
        ("contact_force_N", [True] * 201, "bool"),
        ("contact_force_N", [np.nan] * 201, "finite"),
        ("contact_force_N", [np.inf] * 201, "finite"),
        ("contact_force_N", [-1.0] * 201, "non-negative"),
        ("contact_force_N", [1.0] * 200, "shape"),
        ("W_impulse_J", [np.inf] * 201, "finite"),
        ("W_impulse_J", [-1e-3] * 201, "non-negative"),
        ("W_impulse_J", [[1.0], [2.0, 3.0]], "numeric array"),
    ],
)
def test_channel_dbc_rejects_hostile_records(
    tmp_path: Path, field: str, value: object, pattern: str
) -> None:
    """DbC on the new channels: bool, NaN, inf, out-of-range and wrong types fail."""
    bundle = _bundle(tmp_path, "frozen_reaction", 0.0025, (0.0, 0.0), (-4.0, 1.0))
    bundle[field] = value
    with pytest.raises(RolloutContractError, match=pattern):
        verify_rollout_ledger_conservation(bundle, plant=PLANT)


def test_plantless_zero_channel_bundle_still_passes(tmp_path: Path) -> None:
    """No-plant verification of an impulse-free bundle keeps the trapezoid path."""
    bundle = _bundle(tmp_path, "frozen_reaction", 0.0125, (0.0, 0.0), (1.5, -0.4))
    assert verify_rollout_ledger_conservation(bundle).ok is True
