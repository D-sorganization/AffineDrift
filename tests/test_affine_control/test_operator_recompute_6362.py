"""The verifier compares recorded acceleration channels with the plant, not only each other (#6362).

Every other acceleration check is an identity between recorded channels, so moving gravity
from drift (ztcf) to control (zvcf) kept them all exact. With a plant, the wall-free samples
(those before the switch) are recomputed from the recorded state.
"""

from __future__ import annotations

import copy
import dataclasses
import math
from typing import Any

import numpy as np
import pytest

from src.affine_control.counterfactual_ledger_view import (
    LedgerViewProjectionError,
    project_ledger_view,
)
from src.affine_control.counterfactual_teaching_bundle import (
    build_teaching_bundle,
    load_teaching_bundle_settings,
)
from src.affine_control.rollout_ledger_conservation import (
    _GRAVITY_PARITY_TOL,
    EnergyConservationError,
    RolloutContractError,
    verify_rollout_ledger_conservation,
)
from src.affine_control.shaft_flex_counterfactuals import compute_instantaneous_operators

Payload = dict[str, Any]

SETTINGS = load_teaching_bundle_settings()
PLANT = SETTINGS.plant
PRELOAD_J = SETTINGS.initial_preload_J
SWITCH = 20
MIDSPAN_SWITCH: dict[str, Any] = {"tau_Nm": (2.0, -1.0), "switch_time_s": SWITCH * SETTINGS.dt_s}
# From rest the tip presses on the wall; swinging into it causes an impact event.
PRESSING: dict[str, Any] = {"q0_rad": (-1.0, 0.0), "v0_rad_s": (0.0, 0.0)} | MIDSPAN_SWITCH
IMPACT: dict[str, Any] = {"q0_rad": (0.3, 0.0), "v0_rad_s": (-4.0, 1.0)} | MIDSPAN_SWITCH
CASES: dict[str, dict[str, Any]] = {
    "settings-file": {},
    "high-load": {"tau_Nm": (200.0, 40.0)},
    "frozen_reaction": PRESSING | {"contact_convention": "frozen_reaction"},
    "resolved_contact": IMPACT | {"contact_convention": "resolved_contact"},
}
WALL_FREE = ("settings-file", "high-load")
LEDGER = ("ztcf", "zvcf", "zvbl", "zvcp")
MIDSPAN = ("frozen_reaction", "resolved_contact")
# Sign with which the forgery adds the gravity acceleration to each channel.
GRAVITY_AS_CONTROL = {"zvcf": 1.0, "a_zv_full": 1.0, "zvcp": 1.0, "ztcf": -1.0}


@pytest.fixture(scope="module")
def built() -> dict[str, Payload]:
    return {
        name: build_teaching_bundle(dataclasses.replace(SETTINGS, **changes))
        for name, changes in CASES.items()
    }


@pytest.fixture
def bundles(built: dict[str, Payload]) -> dict[str, Payload]:
    return copy.deepcopy(built)


def _rows(payload: Payload, name: str) -> list[list[float]]:
    rows: list[list[float]] = (payload if name in payload else payload["ledger_components"])[name]
    return rows


def _forge(payload: Payload, samples: slice = slice(None)) -> Payload:
    """Report gravity as control on *samples*; every recorded identity stays closed."""
    for k in range(len(payload["t"]))[samples]:
        state = (np.asarray(payload[name][k]) for name in ("q", "v", "u_ref"))
        gravity = compute_instantaneous_operators(PLANT, *state, PRELOAD_J)["a_grav"]
        assert np.max(np.abs(gravity)) > 1.0
        for name, sign in GRAVITY_AS_CONTROL.items():
            rows = _rows(payload, name)
            rows[k] = (np.asarray(rows[k]) + sign * gravity).tolist()
    return payload


def _refused(channel: str, sample: int) -> str:
    return rf"operator recompute of {channel} failed at sample {sample}: residual \S+ rad/s\^2"


@pytest.mark.parametrize("case", WALL_FREE)
def test_gravity_reported_as_control_is_refused(bundles: dict[str, Payload], case: str) -> None:
    forged = _forge(bundles[case])
    with pytest.raises(EnergyConservationError, match=_refused("ztcf", 0)):
        verify_rollout_ledger_conservation(forged, plant=PLANT)


@pytest.mark.parametrize("case", WALL_FREE)
def test_view_refuses_gravity_reported_as_control(bundles: dict[str, Payload], case: str) -> None:
    message = "bundle failed its gates: " + _refused("ztcf", 0)
    with pytest.raises(LedgerViewProjectionError, match=message) as caught:
        project_ledger_view(_forge(bundles[case]), plant=PLANT)
    assert isinstance(caught.value.__cause__, EnergyConservationError)


@pytest.mark.parametrize("convention", MIDSPAN)
@pytest.mark.parametrize(
    ("samples", "first"),
    [(slice(0, SWITCH), 0), (slice(7, 8), 7), (slice(SWITCH - 1, SWITCH), SWITCH - 1)],
    ids=["all-before-switch", "sample-7", "last-before-switch"],
)
def test_forgery_before_a_midspan_switch_is_refused(
    bundles: dict[str, Payload], convention: str, samples: slice, first: int
) -> None:
    forged = _forge(bundles[convention], samples)
    with pytest.raises(EnergyConservationError, match=_refused("ztcf", first)):
        verify_rollout_ledger_conservation(forged, plant=PLANT)


@pytest.mark.parametrize("convention", MIDSPAN)
def test_known_gap_forgery_from_the_switch_on_is_still_accepted(
    bundles: dict[str, Payload], convention: str
) -> None:
    """KNOWN GAP (#6362): samples at or after the switch are not recomputed yet.

    The bundle does not record the active mask or the multipliers, so the verifier does not
    guess a contact state. When that recompute lands, this must become a refusal.
    """
    bundle = bundles[convention]
    assert np.any(bundle["P_ext"]) or np.any(bundle["contact_force_N"]), "the wall must act"
    report = verify_rollout_ledger_conservation(_forge(bundle, slice(SWITCH, None)), plant=PLANT)
    assert report.operator_samples_recomputed == SWITCH


def test_known_gap_an_earlier_declared_switch_hides_the_forgery(
    bundles: dict[str, Payload],
) -> None:
    """KNOWN GAP (#6362): the scope follows the declared switch, which this forger moves to 0.

    A wall that never presses leaves no trace in the records; only the count shows it.
    """
    forged = _forge(bundles["settings-file"])
    forged["switch_time_s"] = 0.0
    report = verify_rollout_ledger_conservation(forged, plant=PLANT)
    assert report.operator_samples_recomputed == 0


@pytest.mark.parametrize(
    ("channel", "message"),
    [
        ("ztcf", "zvcf/2 ledger closure failed at sample 7"),
        ("zvcf", "zvcf/2 ledger closure failed at sample 7"),
        ("a_total", "zvcf/2 ledger closure failed at sample 7"),
        ("zvbl", "single-gravity-count parity failed at sample 7"),
        ("a_zv_full", "single-gravity-count parity failed at sample 7"),
        ("zvcp", _refused("zvcp", 7)),
    ],
)
def test_single_channel_edits_keep_their_identity_message(
    bundles: dict[str, Payload], channel: str, message: str
) -> None:
    """The identities run first. No identity here reads ``zvcp``, so only the recompute does."""
    _rows(bundles["settings-file"], channel)[7][1] += 1.0
    with pytest.raises(EnergyConservationError, match=message):
        verify_rollout_ledger_conservation(bundles["settings-file"], plant=PLANT)


@pytest.mark.parametrize("name", ["g_scalar_m_s2", "k_shaft_Nm_per_rad"])
def test_bundle_of_another_plant_is_refused(bundles: dict[str, Payload], name: str) -> None:
    """A self-consistent bundle verified against a plant 0.1 percent away from its own."""
    other = dataclasses.replace(PLANT, **{name: getattr(PLANT, name) * 1.001})
    with pytest.raises(EnergyConservationError, match=_refused("ztcf", 0)):
        verify_rollout_ledger_conservation(bundles["settings-file"], plant=other)


def test_recompute_bound_is_exact_at_the_floor(bundles: dict[str, Payload]) -> None:
    """Zero torque recomputes ``zvcf`` as exactly 0, so the gap equals the recorded entry."""
    bundle = bundles["settings-file"]
    row = _rows(bundle, "zvcf")[7]
    assert row == [0.0, 0.0]
    row[0] = _GRAVITY_PARITY_TOL
    verify_rollout_ledger_conservation(bundle, plant=PLANT)
    row[0] = math.nextafter(_GRAVITY_PARITY_TOL, math.inf)
    with pytest.raises(EnergyConservationError, match=_refused("zvcf", 7)):
        verify_rollout_ledger_conservation(bundle, plant=PLANT)


def test_recompute_bound_scales_with_the_row(bundles: dict[str, Payload]) -> None:
    """Above the floor the recomputed row is not a round number, so bracket the bound."""
    row = _rows(bundles["high-load"], "zvcp")[100]
    entry = int(np.argmax(np.abs(row)))
    clean = row[entry]
    assert abs(clean) > 100.0
    row[entry] = clean * (1.0 + 0.9 * _GRAVITY_PARITY_TOL)
    verify_rollout_ledger_conservation(bundles["high-load"], plant=PLANT)
    row[entry] = clean * (1.0 + 1.1 * _GRAVITY_PARITY_TOL)
    with pytest.raises(EnergyConservationError, match=_refused("zvcp", 100)):
        verify_rollout_ledger_conservation(bundles["high-load"], plant=PLANT)


@pytest.mark.parametrize("case", CASES)
def test_report_counts_the_recomputed_samples(bundles: dict[str, Payload], case: str) -> None:
    """Every sample before the switch counts; a switch at the end leaves out the last one."""
    expected = SWITCH if case in MIDSPAN else len(bundles[case]["t"]) - 1
    report = verify_rollout_ledger_conservation(bundles[case], plant=PLANT)
    assert report.operator_samples_recomputed == expected


def test_nothing_is_recomputed_without_a_plant(bundles: dict[str, Payload]) -> None:
    """Plantless acceptance is unchanged: the forgery passes, and the report says why."""
    bundle = bundles["settings-file"]
    assert verify_rollout_ledger_conservation(bundle).operator_samples_recomputed == 0
    assert verify_rollout_ledger_conservation(_forge(bundle)).operator_samples_recomputed == 0


def test_coordinates_the_plant_does_not_have_are_a_contract_error(
    bundles: dict[str, Payload],
) -> None:
    bundle = bundles["settings-file"]
    for name in ("q", "v", "a_total", "a_zv_full", "u_ref", "u_rollout", *LEDGER):
        for row in _rows(bundle, name):
            row.append(0.0)
    for name in ("x_ref_0", "x_rollout_0"):
        bundle[name] = [0.0] * 6
    with pytest.raises(RolloutContractError, match="plant"):
        verify_rollout_ledger_conservation(bundle, plant=PLANT)
