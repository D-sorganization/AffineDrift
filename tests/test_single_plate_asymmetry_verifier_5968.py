"""Failing-first TDD suite for the #5968 Claim-4 recompute verifier.

The single-plate detector-asymmetry reports are frozen dataclasses, but
frozen is not forged-proof: ``dataclasses.replace`` can rewrite a margin,
a CoP, or an inferred wrench and the record still type-checks. This suite
pins a verifier that recomputes every verdict from the stance state and
residuals (float64, relative tolerances) and rejects any record that
disagrees, alongside Design-by-Contract hygiene on the report records.
"""

from __future__ import annotations

import ast
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from scripts.grf_observability.single_plate_detector_asymmetry import (
    AsymmetryVerificationError,
    BilateralStanceState,
    DetectorAsymmetryReport,
    FeasibilityReport,
    SinglePlateContractError,
    evaluate_lead_vs_trail_asymmetry,
    evaluate_physical_feasibility,
    invert_single_plate_wrench,
    verify_detector_asymmetry,
    verify_feasibility_report,
    verify_single_plate_inversion,
)

MOD_PATH = (
    Path(__file__).resolve().parents[1]
    / "scripts/grf_observability/single_plate_detector_asymmetry.py"
)


def _fixture() -> BilateralStanceState:
    return BilateralStanceState(
        p_base_m=np.array([0.0, 0.0, 0.0], dtype=np.float64),
        p_lead_m=np.array([0.25, 0.0, 0.0], dtype=np.float64),
        p_trail_m=np.array([-0.25, 0.0, 0.0], dtype=np.float64),
        w_lead_true=np.array([10.0, 0.0, 680.0, 0.0, 0.0, 0.0], dtype=np.float64),
        w_trail_true=np.array([5.0, 0.0, 20.0, 0.0, 0.0, 0.0], dtype=np.float64),
        hull_lead_m=np.array(
            [[-0.10, -0.05], [0.14, -0.05], [0.14, 0.05], [-0.10, 0.05]],
            dtype=np.float64,
        ),
        hull_trail_m=np.array(
            [[-0.03, -0.03], [0.03, -0.03], [0.03, 0.03], [-0.03, 0.03]],
            dtype=np.float64,
        ),
        mu_friction=0.6,
    )


def _residuals() -> tuple[np.ndarray, ...]:
    return (
        np.array([0.0, 0.0, -30.0, 0.0, 0.0, 0.0]),
        np.array([15.0, 0.0, 0.0, 0.0, 0.0, 0.0]),
        np.array([0.0, 0.0, 0.0, 0.0, -2.0, 0.0]),
    )


def test_ac01_verifier_accepts_freshly_recomputed_asymmetry_report() -> None:
    st = _fixture()
    rep = evaluate_lead_vs_trail_asymmetry(st, _residuals())
    out = verify_detector_asymmetry(st, _residuals(), rep)
    assert out.n_cases == rep.n_cases == 3
    assert out.lead_plate_detected == 3
    assert out.trail_plate_detected == 0
    assert out.asymmetry_delta == 3
    assert out.lead_cases == rep.lead_cases
    assert out.trail_cases == rep.trail_cases


def test_ac02_verifier_rejects_forged_case_margin_inside_valid_record() -> None:
    st = _fixture()
    rep = evaluate_lead_vs_trail_asymmetry(st, _residuals())
    forged_case = replace(
        rep.lead_cases[0],
        friction_margin_N=rep.lead_cases[0].friction_margin_N + 1.0,
    )
    forged = replace(
        rep,
        lead_cases=(forged_case,) + rep.lead_cases[1:],
    )
    with pytest.raises(SinglePlateContractError):
        verify_detector_asymmetry(st, _residuals(), forged)


def test_ac03_verifier_rejects_forged_cop_and_forged_inferred_wrench() -> None:
    st = _fixture()
    hull = st.hull_trail_m
    w = np.array([5.0, 0.0, 20.0, 0.0, 0.0, 0.0])
    feas = evaluate_physical_feasibility(w, hull, mu_friction=0.6)
    assert feas.cop_xy_m is not None
    forged_feas = replace(feas, cop_xy_m=(feas.cop_xy_m[0] + 0.01, feas.cop_xy_m[1]))
    with pytest.raises(SinglePlateContractError):
        verify_feasibility_report(w, hull, forged_feas, mu_friction=0.6)
    ok = verify_feasibility_report(w, hull, feas, mu_friction=0.6)
    assert ok.cop_inside is True

    inv = invert_single_plate_wrench(st, plate_under="lead")
    forged_inv = replace(
        inv, w_inferred_unmeasured=inv.w_inferred_unmeasured + np.array([1.0, 0, 0, 0, 0, 0])
    )
    with pytest.raises(SinglePlateContractError):
        verify_single_plate_inversion(st, forged_inv)
    ok_inv = verify_single_plate_inversion(st, inv)
    np.testing.assert_allclose(ok_inv.w_inferred_unmeasured, inv.w_inferred_unmeasured, rtol=1e-9)


@pytest.mark.parametrize(
    "forged_kwargs",
    [
        {"detected": True},
        {"fz_nonnegative": "yes"},
        {"friction_margin_N": float("nan")},
        {"fz_margin_N": float("inf")},
        {"cop_xy_m": (0.0,)},
        {"cop_margin_m": None},
        {"friction_cone": True, "fz_nonnegative": False},
    ],
)
def test_ac04_feasibility_report_postconditions_fail_closed(forged_kwargs: dict) -> None:
    hull = np.array([[-0.03, -0.03], [0.03, -0.03], [0.03, 0.03], [-0.03, 0.03]])
    feas = evaluate_physical_feasibility(
        np.array([5.0, 0.0, 20.0, 0.0, 0.0, 0.0]), hull, mu_friction=0.6
    )
    with pytest.raises(SinglePlateContractError):
        replace(feas, **forged_kwargs)


@pytest.mark.parametrize(
    "forged_kwargs",
    [
        {"asymmetry_delta": 99},
        {"lead_plate_detected": 0},
        {"n_cases": True},
        {"n_cases": -1},
        {"lead_cases": ()},
    ],
)
def test_ac05_asymmetry_report_postconditions_fail_closed(forged_kwargs: dict) -> None:
    st = _fixture()
    rep = evaluate_lead_vs_trail_asymmetry(st, _residuals())
    with pytest.raises(SinglePlateContractError):
        replace(rep, **forged_kwargs)


@pytest.mark.parametrize(
    "forged_kwargs",
    [
        {"plate_under": "middle"},
        {"linear_overdetermination_eqs": 2},
        {"closure_residual_norm": -1.0},
        {"closure_residual_norm": float("nan")},
        {"w_inferred_unmeasured": np.array([np.nan, 0, 0, 0, 0, 0])},
    ],
)
def test_ac06_inversion_report_postconditions_fail_closed(forged_kwargs: dict) -> None:
    st = _fixture()
    inv = invert_single_plate_wrench(st, plate_under="trail")
    with pytest.raises(SinglePlateContractError):
        replace(inv, **forged_kwargs)


@pytest.mark.parametrize("bad_tol", [True, float("nan"), float("inf"), -1e-9, 1.0, "1e-9"])
def test_ac07_verifier_tolerances_validate_bool_nan_inf_range_type(bad_tol: object) -> None:
    st = _fixture()
    rep = evaluate_lead_vs_trail_asymmetry(st, _residuals())
    with pytest.raises(SinglePlateContractError):
        verify_detector_asymmetry(st, _residuals(), rep, rel_tol=bad_tol)  # type: ignore[arg-type]


@pytest.mark.parametrize("bad_abs", [True, float("nan"), float("inf"), -1.0])
def test_ac08_verifier_abs_tol_validates(bad_abs: object) -> None:
    st = _fixture()
    rep = evaluate_lead_vs_trail_asymmetry(st, _residuals())
    with pytest.raises(SinglePlateContractError):
        verify_detector_asymmetry(st, _residuals(), rep, abs_tol=bad_abs)  # type: ignore[arg-type]


def test_ac09_verifier_rejects_wrong_types_and_does_not_mutate_inputs() -> None:
    st = _fixture()
    residuals = [r.copy() for r in _residuals()]
    snapshot = [r.copy() for r in residuals]
    rep = evaluate_lead_vs_trail_asymmetry(st, residuals)
    with pytest.raises(SinglePlateContractError):
        verify_detector_asymmetry(st, residuals, object())  # type: ignore[arg-type]
    with pytest.raises(SinglePlateContractError):
        verify_single_plate_inversion(object(), rep.lead_cases and invert_single_plate_wrench(st, plate_under="lead"))  # type: ignore[arg-type]
    verify_detector_asymmetry(st, residuals, rep)
    for got, want in zip(residuals, snapshot, strict=True):
        np.testing.assert_array_equal(got, want)


def test_ac10_verifier_relative_tolerance_scales_with_load() -> None:
    st = _fixture()
    rep = evaluate_lead_vs_trail_asymmetry(st, _residuals())
    # A perturbation far below rel_tol * scale passes; one above it fails.
    nudged_case = replace(
        rep.lead_cases[0],
        fz_margin_N=rep.lead_cases[0].fz_margin_N * (1.0 + 1e-12),
    )
    nudged = replace(rep, lead_cases=(nudged_case,) + rep.lead_cases[1:])
    verify_detector_asymmetry(st, _residuals(), nudged)
    shifted_case = replace(
        rep.lead_cases[0],
        fz_margin_N=rep.lead_cases[0].fz_margin_N + 10.0,
    )
    shifted = replace(rep, lead_cases=(shifted_case,) + rep.lead_cases[1:])
    with pytest.raises(SinglePlateContractError):
        verify_detector_asymmetry(st, _residuals(), shifted)


def test_ac11_module_has_no_assert_or_print() -> None:
    tree = ast.parse(MOD_PATH.read_text(encoding="utf-8"))
    assert not any(isinstance(n, ast.Assert) for n in ast.walk(tree))
    assert not any(
        isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print"
        for n in ast.walk(tree)
    )


def test_ac12_records_are_frozen_and_normalized() -> None:
    st = _fixture()
    inv = invert_single_plate_wrench(st, plate_under="lead")
    assert type(inv.linear_overdetermination_eqs) is int
    assert type(inv.closure_residual_norm) is float
    assert inv.w_inferred_unmeasured.flags.writeable is False
    rep: DetectorAsymmetryReport = evaluate_lead_vs_trail_asymmetry(st, _residuals())
    assert type(rep.n_cases) is int
    assert all(type(c.detected) is bool for c in rep.lead_cases)
    feas: FeasibilityReport = rep.lead_cases[0]
    assert type(feas.fz_margin_N) is float


def test_ac13_huge_int_overflow_raises_contract_error() -> None:
    st = _fixture()
    rep = evaluate_lead_vs_trail_asymmetry(st, _residuals())
    huge = 10**400

    with pytest.raises(SinglePlateContractError):
        verify_detector_asymmetry(st, _residuals(), rep, rel_tol=huge)  # type: ignore[arg-type]
    with pytest.raises(SinglePlateContractError):
        verify_detector_asymmetry(st, _residuals(), rep, abs_tol=huge)  # type: ignore[arg-type]

    hull = st.hull_trail_m
    feas = evaluate_physical_feasibility(
        np.array([5.0, 0.0, 20.0, 0.0, 0.0, 0.0]), hull, mu_friction=0.6
    )
    with pytest.raises(SinglePlateContractError):
        replace(feas, fz_margin_N=huge)
    with pytest.raises(SinglePlateContractError):
        replace(feas, cop_xy_m=(huge, 0.0))

    inv = invert_single_plate_wrench(st, plate_under="lead")
    with pytest.raises(SinglePlateContractError):
        replace(inv, closure_residual_norm=huge)
    with pytest.raises(SinglePlateContractError):
        replace(
            inv,
            w_inferred_unmeasured=np.array([huge, 0, 0, 0, 0, 0], dtype=object),
        )


def test_ac14_feasibility_rejects_cop_inside_when_cop_undefined() -> None:
    with pytest.raises(SinglePlateContractError):
        FeasibilityReport(
            fz_nonnegative=True,
            friction_cone=True,
            cop_inside=True,
            detected=False,
            fz_margin_N=10.0,
            friction_margin_N=1.0,
            cop_xy_m=None,
            cop_margin_m=None,
        )


def test_ac15_plate_under_rejects_str_subclass_and_eq_spoof() -> None:
    class FakeStr(str):
        pass

    class FakeEq:
        def __eq__(self, other: object) -> bool:
            return other == "lead"

    st = _fixture()
    inv = invert_single_plate_wrench(st, plate_under="lead")

    with pytest.raises(SinglePlateContractError):
        replace(inv, plate_under=FakeStr("lead"))  # type: ignore[arg-type]
    with pytest.raises(SinglePlateContractError):
        replace(inv, plate_under=FakeEq())  # type: ignore[arg-type]
    with pytest.raises(SinglePlateContractError):
        invert_single_plate_wrench(st, plate_under=FakeStr("lead"))  # type: ignore[arg-type]
    with pytest.raises(SinglePlateContractError):
        invert_single_plate_wrench(st, plate_under=FakeEq())  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("cop_xy_m", (0.0,)),
        ("cop_xy_m", [0.0, 0.0]),
        ("cop_xy_m", ("bad", 0.0)),
        ("cop_xy_m", (10**400, 0.0)),
        ("cop_margin_m", "not_a_float"),
        ("cop_margin_m", 10**400),
        ("cop_margin_m", None),
        ("fz_margin_N", "not_a_float"),
        ("fz_margin_N", 10**400),
        ("friction_margin_N", "not_a_float"),
    ],
)
def test_ac16_compare_feasibility_rejects_setattr_forged_fields(field: str, value: object) -> None:
    st = _fixture()
    hull = st.hull_trail_m
    w = np.array([5.0, 0.0, 20.0, 0.0, 0.0, 0.0])
    forged = evaluate_physical_feasibility(w, hull, mu_friction=0.6)
    object.__setattr__(forged, field, value)
    with pytest.raises(AsymmetryVerificationError):
        verify_feasibility_report(w, hull, forged, mu_friction=0.6)


@pytest.mark.parametrize("value", [10**400, "0.0", None])
def test_ac17_inversion_verifier_rejects_forged_closure_residual(value: object) -> None:
    st = _fixture()
    forged = invert_single_plate_wrench(st, plate_under="lead")
    object.__setattr__(forged, "closure_residual_norm", value)
    with pytest.raises(AsymmetryVerificationError):
        verify_single_plate_inversion(st, forged)


@pytest.mark.parametrize(
    "value",
    [
        "abc",
        np.array(["a"] * 6, dtype="<U1"),
        None,
        np.zeros(5, dtype=np.float64),
    ],
)
def test_ac18_inversion_verifier_rejects_forged_w_inferred(value: object) -> None:
    st = _fixture()
    forged = invert_single_plate_wrench(st, plate_under="lead")
    object.__setattr__(forged, "w_inferred_unmeasured", value)
    with pytest.raises(AsymmetryVerificationError):
        verify_single_plate_inversion(st, forged)


@pytest.mark.parametrize("value", [0.0, False])
def test_ac19_inversion_verifier_requires_int_overdetermination(value: object) -> None:
    st = _fixture()
    forged = invert_single_plate_wrench(st, plate_under="lead")
    object.__setattr__(forged, "linear_overdetermination_eqs", value)
    with pytest.raises(AsymmetryVerificationError):
        verify_single_plate_inversion(st, forged)


def test_ac20_detector_verifier_rejects_truncated_lead_cases() -> None:
    st = _fixture()
    forged = evaluate_lead_vs_trail_asymmetry(st, _residuals())
    object.__setattr__(forged, "lead_cases", forged.lead_cases[:2])
    with pytest.raises(AsymmetryVerificationError):
        verify_detector_asymmetry(st, _residuals(), forged)


def test_ac21_detector_verifier_rejects_truncated_trail_cases() -> None:
    st = _fixture()
    forged = evaluate_lead_vs_trail_asymmetry(st, _residuals())
    object.__setattr__(forged, "trail_cases", forged.trail_cases[:2])
    with pytest.raises(AsymmetryVerificationError):
        verify_detector_asymmetry(st, _residuals(), forged)


def test_ac22_detector_verifier_rejects_none_lead_case() -> None:
    st = _fixture()
    forged = evaluate_lead_vs_trail_asymmetry(st, _residuals())
    object.__setattr__(forged, "lead_cases", (None,) + forged.lead_cases[1:])
    with pytest.raises(AsymmetryVerificationError):
        verify_detector_asymmetry(st, _residuals(), forged)


def test_ac23_detector_verifier_rejects_none_trail_case() -> None:
    st = _fixture()
    forged = evaluate_lead_vs_trail_asymmetry(st, _residuals())
    object.__setattr__(forged, "trail_cases", (None,) + forged.trail_cases[1:])
    with pytest.raises(AsymmetryVerificationError):
        verify_detector_asymmetry(st, _residuals(), forged)


@pytest.mark.parametrize(
    "field",
    ["n_cases", "lead_plate_detected", "trail_plate_detected", "asymmetry_delta"],
)
def test_ac24_detector_verifier_requires_int_counts(field: str) -> None:
    st = _fixture()
    forged = evaluate_lead_vs_trail_asymmetry(st, _residuals())
    object.__setattr__(forged, field, float(getattr(forged, field)))
    with pytest.raises(AsymmetryVerificationError):
        verify_detector_asymmetry(st, _residuals(), forged)


@pytest.mark.parametrize("field", ["lead_cases", "trail_cases"])
def test_ac25_detector_verifier_requires_tuple_cases(field: str) -> None:
    st = _fixture()
    forged = evaluate_lead_vs_trail_asymmetry(st, _residuals())
    object.__setattr__(forged, field, list(getattr(forged, field)))
    with pytest.raises(AsymmetryVerificationError):
        verify_detector_asymmetry(st, _residuals(), forged)
