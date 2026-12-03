"""Python parity with the shared momentum and energy ledger fixture (#5886).

Expected values are closed form. The browser mirror is checked by
``tests/momentum-energy-ledger-parity.test.js`` against this same file.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.affine_control.momentum_energy_ledger import (
    advance_constant_wrench,
    advance_constant_wrenches,
    segment_ledger,
    system_ledger,
)

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "momentum_energy_ledger_analytic.json"
FIXTURE = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
_SPINNING = FIXTURE["ledgers"][0]["state"]


def _close(actual: float, expected: float, tolerance: dict[str, float], label: str) -> None:
    bound = tolerance["abs"] + tolerance["rel"] * abs(expected)
    gap = abs(actual - expected)
    assert gap <= bound, f"{label}: |{actual} - {expected}| = {gap} > {bound}"


def _close_record(
    actual: dict[str, float],
    expected: dict[str, float],
    tolerance: dict[str, float],
    label: str,
) -> None:
    assert set(actual) == set(expected), label
    for key, value in expected.items():
        _close(actual[key], value, tolerance, f"{label}.{key}")


def _closure_balance(initial: dict[str, float], final: dict[str, float]) -> dict[str, float]:
    """Ledger deltas the balance must reproduce: impulse-momentum and work-energy."""
    return {
        "linear_impulse_x": final["linear_momentum_x"] - initial["linear_momentum_x"],
        "linear_impulse_y": final["linear_momentum_y"] - initial["linear_momentum_y"],
        "angular_impulse_about_origin": final["angular_momentum_about_origin"]
        - initial["angular_momentum_about_origin"],
        "work_at_com": final["mechanical_energy"] - initial["mechanical_energy"],
    }


def test_fixture_declares_the_versioned_tolerance_policy() -> None:
    assert FIXTURE["schema"] == "affinedrift/momentum-energy-ledger-analytic/v2"
    tolerance = FIXTURE["tolerance"]
    assert tolerance["policy"] == "adr-0002-closed-form/v1"
    assert tolerance["abs"] <= 1e-12
    assert tolerance["rel"] <= 1e-12


def test_analytic_ledgers_match_the_shared_fixture() -> None:
    tolerance = FIXTURE["tolerance"]
    for case in FIXTURE["ledgers"]:
        actual = segment_ledger(case["state"], FIXTURE["gravity"])
        _close_record(actual, case["expected"], tolerance, case["id"])


def test_analytic_intervals_match_the_shared_fixture() -> None:
    tolerance = FIXTURE["tolerance"]
    gravity = FIXTURE["gravity"]
    for case in FIXTURE["intervals"]:
        advanced = advance_constant_wrench(case["state"], case["wrench"], gravity, case["duration"])
        label = case["id"]
        _close_record(advanced["final_state"], case["expected_state"], tolerance, label)
        final = segment_ledger(advanced["final_state"], gravity)
        _close_record(final, case["expected_ledger"], tolerance, f"{label}.ledger")
        _close_record(advanced["balance"], case["expected_balance"], tolerance, f"{label}.balance")
        expected_initial = segment_ledger(case["state"], gravity)
        closure = _closure_balance(expected_initial, final)
        _close_record(case["expected_balance"], closure, tolerance, f"{label}.closure")


def test_analytic_systems_match_the_shared_fixture() -> None:
    tolerance = FIXTURE["tolerance"]
    gravity = FIXTURE["gravity"]
    for case in FIXTURE["systems"]:
        label = case["id"]
        initial = system_ledger(case["segments"], gravity)
        _close_record(initial, case["expected_ledger"], tolerance, f"{label}.initial")
        advanced = advance_constant_wrenches(
            case["segments"], case["wrenches"], gravity, case["duration"]
        )
        assert len(advanced["final_states"]) == len(case["expected_final_states"])
        for index, (actual, expected) in enumerate(
            zip(advanced["final_states"], case["expected_final_states"], strict=True)
        ):
            _close_record(actual, expected, tolerance, f"{label}.final[{index}]")
        final = system_ledger(advanced["final_states"], gravity)
        _close_record(final, case["expected_final_ledger"], tolerance, f"{label}.final_ledger")
        _close_record(advanced["balance"], case["expected_balance"], tolerance, f"{label}.balance")
        closure = _closure_balance(initial, final)
        _close_record(advanced["balance"], closure, tolerance, f"{label}.closure")


@pytest.mark.parametrize(
    ("state", "gravity", "message"),
    [
        ({**_SPINNING, "mass": 0.0}, 10.0, "mass must be positive"),
        ({**_SPINNING, "inertia_about_com": -0.1}, 10.0, "inertia_about_com must be non-negative"),
        (_SPINNING, -1.0, "gravity must be non-negative"),
        ({**_SPINNING, "mass": True}, 10.0, "state.mass must be a finite number"),
        ("segment", 10.0, "state must be an object"),
    ],
)
def test_ledger_rejects_invalid_inputs(state: object, gravity: float, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        segment_ledger(state, gravity)


def test_interval_rejects_zero_duration_and_torque_on_a_point_mass() -> None:
    point = FIXTURE["ledgers"][1]["state"]
    wrench = {"force_x": 0.0, "force_y": 0.0, "torque_about_com": 0.0}
    with pytest.raises(ValueError, match="duration must be positive"):
        advance_constant_wrench(point, wrench, FIXTURE["gravity"], 0.0)
    with pytest.raises(ValueError, match="torque_about_com requires positive inertia"):
        advance_constant_wrench(
            point,
            {**wrench, "torque_about_com": 1.0},
            FIXTURE["gravity"],
            0.2,
        )


@pytest.mark.parametrize(
    ("segments", "message"),
    [
        ([], "segments must contain at least one entry"),
        ("segments", "segments must be a list"),
        ([_SPINNING, "segment"], "state must be an object"),
    ],
)
def test_system_ledger_rejects_invalid_segment_lists(segments: object, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        system_ledger(segments, FIXTURE["gravity"])


def test_system_advance_rejects_mismatched_wrench_lists() -> None:
    zero = {"force_x": 0.0, "force_y": 0.0, "torque_about_com": 0.0}
    with pytest.raises(ValueError, match="wrenches must contain at least one entry"):
        advance_constant_wrenches([_SPINNING], [], FIXTURE["gravity"], 0.2)
    with pytest.raises(ValueError, match="wrenches must match segments"):
        advance_constant_wrenches([_SPINNING, _SPINNING], [zero], FIXTURE["gravity"], 0.2)
    with pytest.raises(ValueError, match="wrenches must be a list"):
        advance_constant_wrenches([_SPINNING], zero, FIXTURE["gravity"], 0.2)
