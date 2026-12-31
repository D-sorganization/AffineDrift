"""Single-plate evidence must preserve the observed types and CoP availability (#5968)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest

from scripts.grf_observability.single_plate_detector_asymmetry import (
    AsymmetryVerificationError,
    BilateralStanceState,
    SinglePlateContractError,
    evaluate_lead_vs_trail_asymmetry,
    evaluate_physical_feasibility,
    invert_single_plate_wrench,
    verify_detector_asymmetry,
    verify_feasibility_report,
    verify_single_plate_inversion,
)

HULL = np.array([[-0.10, -0.04], [0.10, -0.04], [0.10, 0.04], [-0.10, 0.04]])
LOADED = np.array([0.0, 0.0, 100.0, 0.0, 0.0, 0.0])
MU = 0.6


@pytest.fixture
def stance() -> BilateralStanceState:
    return BilateralStanceState(
        np.zeros(3),
        np.array([0.2, 0.0, 0.0]),
        np.array([-0.2, 0.0, 0.0]),
        LOADED,
        LOADED,
        HULL,
        HULL,
        MU,
    )


@pytest.mark.parametrize(
    ("field", "substitute"),
    [
        ("detected", 0),
        ("fz_nonnegative", 1),
        ("cop_inside", "false"),
        ("friction_cone", np.ones(2)),
    ],
)
def test_verifier_never_coerces_declared_flags(field: str, substitute: object) -> None:
    report = evaluate_physical_feasibility(LOADED, HULL, mu_friction=MU)
    object.__setattr__(report, field, substitute)
    with pytest.raises(AsymmetryVerificationError, match=field):
        verify_feasibility_report(LOADED, HULL, report, mu_friction=MU)


@pytest.mark.parametrize("margin", [0.0, True, float("nan"), float("inf"), 10**400])
def test_unloaded_foot_cannot_have_a_cop_margin(margin: object) -> None:
    unloaded = np.zeros(6)
    report = evaluate_physical_feasibility(unloaded, HULL, mu_friction=MU)
    assert report.cop_xy_m is None
    assert verify_feasibility_report(unloaded, HULL, report, mu_friction=MU).cop_margin_m is None
    object.__setattr__(report, "cop_margin_m", margin)
    with pytest.raises(AsymmetryVerificationError, match="cop_margin_m"):
        verify_feasibility_report(unloaded, HULL, report, mu_friction=MU)


def test_batch_verifier_checks_the_unmeasured_foot(stance: BilateralStanceState) -> None:
    cases = [-LOADED]
    report = evaluate_lead_vs_trail_asymmetry(stance, cases)
    assert report.trail_cases[0].cop_xy_m is None
    object.__setattr__(report.trail_cases[0], "cop_margin_m", 0.0)
    with pytest.raises(AsymmetryVerificationError, match=r"trail_cases\[0\].cop_margin_m"):
        verify_detector_asymmetry(stance, cases, report)


@pytest.mark.parametrize("zero", [False, np.bool_(False)])
def test_a_boolean_cannot_substitute_for_a_wrench_component(
    stance: BilateralStanceState, zero: object
) -> None:
    report = invert_single_plate_wrench(stance, plate_under="lead")
    mixed: Any = [zero, *LOADED[1:]]
    object.__setattr__(report, "w_inferred_unmeasured", mixed)
    with pytest.raises(AsymmetryVerificationError, match="w_inferred_unmeasured"):
        verify_single_plate_inversion(stance, report)
    with pytest.raises(SinglePlateContractError, match="wrench_local"):
        evaluate_physical_feasibility(mixed, HULL, mu_friction=MU)


def test_recursive_wrench_fails_as_a_contract_error() -> None:
    recursive: Any = []
    recursive.append(recursive)
    with pytest.raises(SinglePlateContractError, match="wrench_local"):
        evaluate_physical_feasibility(recursive, HULL, mu_friction=MU)


@pytest.mark.parametrize("bad", [10**400, float("nan"), float("inf"), "0.0", 1j])
def test_invalid_mixed_components_have_a_typed_error(bad: object) -> None:
    mixed: Any = [bad, *LOADED[1:]]
    with pytest.raises(SinglePlateContractError, match="wrench_local"):
        evaluate_physical_feasibility(mixed, HULL, mu_friction=MU)


def test_valid_batch_verifies_both_loaded_and_unloaded_feet(stance: BilateralStanceState) -> None:
    cases = [np.zeros(6), -LOADED]
    expected = evaluate_lead_vs_trail_asymmetry(stance, cases)
    checked = verify_detector_asymmetry(stance, cases, expected)
    assert checked.lead_plate_detected == checked.trail_plate_detected == 1
    assert checked.lead_cases[0].cop_margin_m == pytest.approx(0.04)
    assert checked.trail_cases[1].cop_margin_m is None


def test_valid_mixed_real_components_keep_the_same_physical_verdict() -> None:
    mixed: Any = (0, 0, np.float32(100), np.int64(0), 0.0, 0)
    expected = evaluate_physical_feasibility(LOADED, HULL, mu_friction=MU)
    assert evaluate_physical_feasibility(mixed, HULL, mu_friction=MU) == expected
