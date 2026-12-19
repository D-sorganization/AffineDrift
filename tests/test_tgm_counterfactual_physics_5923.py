"""Failing-first TDD suite for #5923 WP-2 counterfactual physics audit gate."""

from __future__ import annotations

import ast
import dataclasses
import math
import re
from pathlib import Path
from typing import Any

import pytest

from src.tools.tgm_counterfactual_physics_5923 import (
    SCHEMA_VERSION,
    HoldLockStatus,
    InertialImpulseAuditResult,
    ZeroCoupleAuditResult,
    audit_counterfactual_physics_gate,
    audit_pr_hold_lock,
    evaluate_c02_27_zero_couple,
    evaluate_cg03_angular_impulse,
)
from src.tools.tgm_counterfactual_physics_5923_guards import (
    CounterfactualClassificationError,
    CounterfactualPhysicsError,
    HoldLockViolationError,
    InertialImpulseContractError,
    PreCoercionNumericError,
    canonicalize_finite_float,
)

SRC_PATH = (
    Path(__file__).resolve().parents[1] / "src" / "tools" / "tgm_counterfactual_physics_5923.py"
)

VALID_HOLD = {
    "pr_number": 5922,
    "draft": True,
    "auto_merge_enabled": False,
    "labels": ["do-not-merge", "needs-owner", "large-pr-approved"],
}


def test_c02_27_classification_contradicted_partly_supported_and_unfalsifiable() -> None:
    refuted = evaluate_c02_27_zero_couple(
        baseline_target=45.0,
        counterfactual_target=45.0 + 5e-10,
        wrist_couple_series_nm=[0.0, -0.0, 0.0],
        observable_prediction="impact_clubhead_speed_mps",
        feasible=True,
        atol=1e-9,
        rtol=1e-9,
    )
    assert refuted.verdict == "Contradicted"
    assert refuted.hits_same_target is True
    assert refuted.wrist_couple_necessary is False
    assert refuted.unfalsifiable_feel_only is False
    assert math.copysign(1.0, refuted.max_abs_wrist_couple_nm) > 0.0

    partial = evaluate_c02_27_zero_couple(
        baseline_target=45.0,
        counterfactual_target=41.2,
        wrist_couple_series_nm=[0.0, 0.0],
        observable_prediction="impact_clubhead_speed_mps",
        feasible=True,
        atol=1e-9,
        rtol=1e-9,
    )
    assert partial.verdict == "Partly supported"
    assert partial.hits_same_target is False
    assert partial.wrist_couple_necessary is True

    feel_only = evaluate_c02_27_zero_couple(
        baseline_target=45.0,
        counterfactual_target=45.0,
        wrist_couple_series_nm=[0.0],
        observable_prediction="   ",
    )
    assert feel_only.verdict == "Unfalsifiable"
    assert feel_only.unfalsifiable_feel_only is True

    with pytest.raises(CounterfactualClassificationError):
        evaluate_c02_27_zero_couple(
            baseline_target=45.0,
            counterfactual_target=45.0,
            wrist_couple_series_nm=[0.0, 0.5],
            observable_prediction="impact_clubhead_speed_mps",
        )


def test_cg03_inertial_impulse_and_segment_peak_proxy_rejection() -> None:
    clean = evaluate_cg03_angular_impulse(
        reference_point_id="inertial_origin_O",
        is_inertial_reference=True,
        delta_l_o_nms=[1.2, -0.5, 4.0],
        external_impulses_nms={
            "grip": [1.2, -0.2, 4.5],
            "gravity": [0.0, -0.3, -0.5],
        },
        uses_segment_peak_proxy=False,
    )
    assert clean.conserved is True
    assert clean.impulse_residual_nms <= 1e-12
    assert clean.non_identifiable_proxy is False

    proxy = evaluate_cg03_angular_impulse(
        reference_point_id="inertial_origin_O",
        is_inertial_reference=True,
        delta_l_o_nms=[1.2, -0.5, 4.0],
        external_impulses_nms={
            "grip": [1.2, -0.2, 4.5],
            "gravity": [0.0, -0.3, -0.5],
        },
        uses_segment_peak_proxy=True,
    )
    assert proxy.segment_peak_proxy_rejected is True
    assert proxy.non_identifiable_proxy is True

    with pytest.raises(InertialImpulseContractError):
        evaluate_cg03_angular_impulse(
            reference_point_id="body_pelvis_frame",
            is_inertial_reference=False,
            delta_l_o_nms=[0.0, 0.0, 0.0],
            external_impulses_nms={"grip": [0.0, 0.0, 0.0], "gravity": [0.0, 0.0, 0.0]},
        )

    with pytest.raises(InertialImpulseContractError):
        evaluate_cg03_angular_impulse(
            reference_point_id="inertial_origin_O",
            is_inertial_reference=True,
            delta_l_o_nms=[1.0, 0.0, 0.0],
            external_impulses_nms={"grip": [1.0, 0.0, 0.0]},
        )


def test_pr_5922_hold_lock_invariants_and_receipt_determinism() -> None:
    lock = audit_pr_hold_lock(VALID_HOLD)
    assert lock.locked is True and lock.pr_number == 5922

    bad_cases = [
        {**VALID_HOLD, "pr_number": 5923},
        {**VALID_HOLD, "pr_number": True},
        {**VALID_HOLD, "draft": False},
        {**VALID_HOLD, "auto_merge_enabled": True},
        {**VALID_HOLD, "labels": ["do-not-merge"]},
    ]
    for bad in bad_cases:
        with pytest.raises(HoldLockViolationError):
            audit_pr_hold_lock(bad)

    c02 = evaluate_c02_27_zero_couple(
        45.0, 45.0, [0.0], observable_prediction="impact_clubhead_speed_mps"
    )
    cg03_ok = evaluate_cg03_angular_impulse(
        "inertial_origin_O",
        True,
        [0.0, 0.0, 2.0],
        {"grip": [0.0, 0.0, 2.5], "gravity": [0.0, 0.0, -0.5]},
    )
    r1 = audit_counterfactual_physics_gate(VALID_HOLD, c02, cg03_ok)
    r2 = audit_counterfactual_physics_gate(VALID_HOLD, c02, cg03_ok)
    assert r1.schema_version == SCHEMA_VERSION
    assert r1.passed is True
    assert r1.receipt_sha256 == r2.receipt_sha256
    assert re.fullmatch(r"[0-9a-f]{64}", r1.receipt_sha256)
    with pytest.raises(dataclasses.FrozenInstanceError):
        r1.passed = False  # type: ignore[misc]

    cg03_proxy = evaluate_cg03_angular_impulse(
        "inertial_origin_O",
        True,
        [0.0, 0.0, 2.0],
        {"grip": [0.0, 0.0, 2.5], "gravity": [0.0, 0.0, -0.5]},
        uses_segment_peak_proxy=True,
    )
    assert audit_counterfactual_physics_gate(VALID_HOLD, c02, cg03_proxy).passed is False


@pytest.mark.parametrize(
    "bad", [True, False, 1 + 0j, float("nan"), float("inf"), float("-inf"), "1.0"]
)
def test_pre_coercion_numeric_guards_and_neg_zero(bad: object) -> None:
    with pytest.raises(PreCoercionNumericError):
        canonicalize_finite_float(bad, name="x")
    canon = canonicalize_finite_float(-0.0, name="neg_zero")
    assert canon == 0.0 and math.copysign(1.0, canon) > 0.0


@pytest.mark.parametrize("src_path", [SRC_PATH, SRC_PATH.with_name(SRC_PATH.stem + "_guards.py")])
def test_source_ast_has_no_assert_or_print(src_path: Path) -> None:
    tree = ast.parse(src_path.read_text(encoding="utf-8"))
    assert not any(isinstance(n, ast.Assert) for n in ast.walk(tree))
    calls = [
        n.func.id
        for n in ast.walk(tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
    ]
    assert "print" not in calls


def _valid_cg03_result(*, uses_segment_peak_proxy: bool = False) -> InertialImpulseAuditResult:
    return evaluate_cg03_angular_impulse(
        "inertial_origin_O",
        True,
        [0.0, 0.0, 2.0],
        {"grip": [0.0, 0.0, 2.5], "gravity": [0.0, 0.0, -0.5]},
        uses_segment_peak_proxy=uses_segment_peak_proxy,
    )


def _cg03_kwargs(**overrides: Any) -> dict[str, Any]:
    return {**dataclasses.asdict(_valid_cg03_result()), **overrides}


def test_forged_zero_couple_records_are_rejected() -> None:
    with pytest.raises(TypeError):
        ZeroCoupleAuditResult(  # type: ignore[call-arg]
            claim_id="C02-27",
            verdict="Contradicted",
            hits_same_target=True,
            wrist_couple_necessary=False,
            target_residual=999.0,
            max_abs_wrist_couple_nm=50.0,
            unfalsifiable_feel_only=False,
        )
    valid = evaluate_c02_27_zero_couple(
        45.0, 45.0, [0.0], observable_prediction="impact_clubhead_speed_mps"
    )
    assert valid.verdict == "Contradicted"
    forged_cases: list[dict[str, Any]] = [
        {
            "verdict": "FAKE",
            "hits_same_target": True,
            "wrist_couple_necessary": True,
            "target_residual": 999.0,
            "max_abs_wrist_couple_nm": 50.0,
            "unfalsifiable_feel_only": True,
        },
        {"verdict": "Contradicted", "hits_same_target": False, "wrist_couple_necessary": True},
        {
            "verdict": "Unfalsifiable",
            "hits_same_target": False,
            "wrist_couple_necessary": True,
            "unfalsifiable_feel_only": True,
        },
        {"hits_same_target": 1},
        {"target_residual": float("inf")},
        {"target_residual": -1.0},
        {"target_residual": -0.0},
        # Forged residual exceeding tolerance while claiming hits_same_target=True
        {"target_residual": 999.0, "hits_same_target": True},
        # Forged non-zero wrist couple while claiming falsifiable zero-couple verdict
        {"max_abs_wrist_couple_nm": 50.0},
        # Forged infeasible run claiming hits_same_target=True
        {"feasible": False, "hits_same_target": True},
        # Forged zero tolerances
        {"target_atol": 0.0, "target_rtol": 0.0},
    ]
    for overrides in forged_cases:
        with pytest.raises(CounterfactualClassificationError):
            dataclasses.replace(valid, **overrides)


def test_forged_inertial_impulse_records_are_rejected() -> None:
    with pytest.raises(TypeError):
        InertialImpulseAuditResult(  # type: ignore[call-arg]
            claim_id="CG-03",
            reference_point_id="",
            impulse_sources=("only_grip",),
            impulse_residual_nms=999.0,
            conserved=True,
            segment_peak_proxy_rejected=True,
            non_identifiable_proxy=False,
        )
    forged_cg03: list[dict[str, Any]] = [
        {"reference_point_id": "", "non_identifiable_proxy": False},
        {"impulse_sources": ("only_grip",)},
        {"impulse_residual_nms": 999.0},
        {"segment_peak_proxy_rejected": True, "non_identifiable_proxy": False},
    ]
    for overrides in forged_cg03:
        with pytest.raises(InertialImpulseContractError):
            InertialImpulseAuditResult(**_cg03_kwargs(**overrides))
    valid = _valid_cg03_result()
    assert valid.conserved is True


def test_forged_hold_lock_records_are_rejected() -> None:
    with pytest.raises(HoldLockViolationError):
        HoldLockStatus(
            pr_number=5922,
            draft=False,
            auto_merge_enabled=False,
            labels=("do-not-merge", "needs-owner"),
            locked=True,
        )
    with pytest.raises(HoldLockViolationError):
        HoldLockStatus(
            pr_number=5923,
            draft=True,
            auto_merge_enabled=False,
            labels=("do-not-merge", "needs-owner"),
            locked=True,
        )
    with pytest.raises(HoldLockViolationError):
        HoldLockStatus(
            pr_number=5922,
            draft=True,
            auto_merge_enabled=False,
            labels=("do-not-merge",),
            locked=True,
        )
    with pytest.raises(HoldLockViolationError):
        HoldLockStatus(
            pr_number=True,
            draft=True,
            auto_merge_enabled=False,
            labels=("do-not-merge", "needs-owner"),
            locked=True,
        )
    assert audit_pr_hold_lock(VALID_HOLD).locked is True


def test_forged_receipt_records_are_rejected() -> None:
    c02 = evaluate_c02_27_zero_couple(
        45.0, 45.0, [0.0], observable_prediction="impact_clubhead_speed_mps"
    )
    receipt = audit_counterfactual_physics_gate(VALID_HOLD, c02, _valid_cg03_result())
    assert receipt.passed is True
    with pytest.raises(CounterfactualPhysicsError):
        dataclasses.replace(receipt, receipt_sha256="0" * 64)
    with pytest.raises(CounterfactualPhysicsError):
        dataclasses.replace(receipt, passed=False)
    with pytest.raises(CounterfactualPhysicsError):
        dataclasses.replace(receipt, issue_number=5923.0)  # type: ignore[arg-type]
    proxy_receipt = audit_counterfactual_physics_gate(
        VALID_HOLD, c02, _valid_cg03_result(uses_segment_peak_proxy=True)
    )
    assert proxy_receipt.passed is False
    with pytest.raises(CounterfactualPhysicsError):
        dataclasses.replace(proxy_receipt, passed=True)


def test_cg03_norm_scaled_conservation_handles_large_finite_vectors() -> None:
    scale = 1e200
    delta = [scale * (1.0 + 1e-13), 0.0, 0.0]
    result = evaluate_cg03_angular_impulse(
        "inertial_origin_O",
        True,
        delta,
        {"grip": [scale, 0.0, 0.0], "gravity": [0.0, 0.0, 0.0]},
    )
    assert result.conserved is True
    assert math.isfinite(result.impulse_norm_nms)
    assert math.isfinite(result.impulse_residual_nms)


def test_cg03_norm_scaled_conservation_accepts_relative_roundoff() -> None:
    scale = 1e6
    delta = [scale * (1.0 + 1e-13), 0.0, 0.0]
    result = evaluate_cg03_angular_impulse(
        "inertial_origin_O",
        True,
        delta,
        {"grip": [scale, 0.0, 0.0], "gravity": [0.0, 0.0, 0.0]},
    )
    assert result.conserved is True
    strict = evaluate_cg03_angular_impulse(
        "inertial_origin_O",
        True,
        delta,
        {"grip": [scale, 0.0, 0.0], "gravity": [0.0, 0.0, 0.0]},
        atol_nms=1e-12,
        rtol=0.0,
    )
    assert strict.conserved is False


def test_cg03_rejects_colliding_normalized_impulse_keys() -> None:
    with pytest.raises(InertialImpulseContractError):
        evaluate_cg03_angular_impulse(
            "inertial_origin_O",
            True,
            [0.0, 0.0, 0.0],
            {
                "grip": [0.0, 0.0, 0.0],
                " grip ": [0.0, 0.0, 0.0],
                "gravity": [0.0, 0.0, 0.0],
            },
        )


_C02_BASE: dict[str, Any] = {
    "baseline_target": 45.0,
    "counterfactual_target": 45.0,
    "wrist_couple_series_nm": [0.0],
    "observable_prediction": "impact_clubhead_speed_mps",
}

_CG03_BASE: dict[str, Any] = {
    "reference_point_id": "inertial_origin_O",
    "is_inertial_reference": True,
    "delta_l_o_nms": [0.0, 0.0, 0.0],
    "external_impulses_nms": {
        "grip": [0.0, 0.0, 0.0],
        "gravity": [0.0, 0.0, 0.0],
    },
}


@pytest.mark.parametrize(
    "override",
    [
        {"atol": -1.0},
        {"rtol": -1.0},
        {"atol": 0.0, "rtol": 0.0},
        {"atol": True},
        {"rtol": float("nan")},
        {"couple_atol_nm": -1.0},
        {"couple_atol_nm": float("inf")},
        {"feasible": 1},
        {"observable_prediction": 123},
        {"claim_id": ""},
        {"claim_id": 7},
        {"wrist_couple_series_nm": ""},
        {"wrist_couple_series_nm": []},
        {"wrist_couple_series_nm": [0.0, float("inf")]},
        {"wrist_couple_series_nm": "abc"},
        {"baseline_target": True},
        {"baseline_target": "45"},
        {"counterfactual_target": float("nan")},
    ],
)
def test_c02_27_rejects_out_of_range_and_wrong_type_inputs(override: dict[str, Any]) -> None:
    with pytest.raises(CounterfactualPhysicsError):
        evaluate_c02_27_zero_couple(**{**_C02_BASE, **override})


@pytest.mark.parametrize(
    "override",
    [
        {"atol_nms": -1.0},
        {"atol_nms": 0.0, "rtol": -1.0},
        {"atol_nms": 0.0, "rtol": 0.0},
        {"atol_nms": True},
        {"atol_nms": float("inf")},
        {"rtol": float("nan")},
        {"is_inertial_reference": 1},
        {"uses_segment_peak_proxy": 1},
        {"reference_point_id": ""},
        {"reference_point_id": 7},
        {"claim_id": 5},
        {"delta_l_o_nms": [1.0, 0.0]},
        {"delta_l_o_nms": "abc"},
        {"delta_l_o_nms": [1.0, 0.0, float("nan")]},
        {"external_impulses_nms": [("grip", [0.0, 0.0, 0.0])]},
        {"external_impulses_nms": {"grip": [0.0, 0.0], "gravity": [0.0, 0.0]}},
        {"external_impulses_nms": {"grip": [0.0, 0.0, 0.0], "": [0.0, 0.0, 0.0]}},
        {"external_impulses_nms": {"grip": [0.0, 0.0, 0.0], 5: [0.0, 0.0, 0.0]}},
    ],
)
def test_cg03_rejects_out_of_range_and_wrong_type_inputs(override: dict[str, Any]) -> None:
    with pytest.raises(CounterfactualPhysicsError):
        evaluate_cg03_angular_impulse(**{**_CG03_BASE, **override})


def test_cg03_impulse_sum_overflow_fails_closed() -> None:
    with pytest.raises(PreCoercionNumericError, match="overflows"):
        evaluate_cg03_angular_impulse(
            "O",
            True,
            (0.0, 0.0, 0.0),
            {"grip": (1e308, 0.0, 0.0), "gravity": (1e308, 0.0, 0.0)},
        )


# ---------------------------------------------------------------------------
# Audit findings on head afe918a5 (P0-1, P0-2, P1-1, P1-2, P2).
# ---------------------------------------------------------------------------


def _feel_only_c02() -> ZeroCoupleAuditResult:
    return evaluate_c02_27_zero_couple(45.0, 45.0, [0.0], observable_prediction="   ")


def test_gate_passed_follows_ens_5923_cp_01_postcondition() -> None:
    # ENS-5923-CP-01: passed == hold_lock.locked and cg_03.conserved and not proxy;
    # C02-27 is a validated, hashed classification, not a gate criterion.
    feel_only = _feel_only_c02()
    assert feel_only.verdict == "Unfalsifiable"
    receipt = audit_counterfactual_physics_gate(VALID_HOLD, feel_only, _valid_cg03_result())
    assert receipt.passed is True
    with pytest.raises(CounterfactualPhysicsError):
        dataclasses.replace(receipt, passed=False)


@pytest.mark.parametrize("observable", [None, "", "   "])
def test_c02_27_nonzero_couple_without_observable_is_rejected(observable: str | None) -> None:
    with pytest.raises(CounterfactualClassificationError):
        evaluate_c02_27_zero_couple(45.0, 45.0, [1e6], observable_prediction=observable)
    with pytest.raises(CounterfactualClassificationError):
        dataclasses.replace(
            _feel_only_c02(), wrist_couple_series_nm=(1e6,), max_abs_wrist_couple_nm=1e6
        )


def test_forged_cg03_norm_cannot_inflate_tolerance() -> None:
    with pytest.raises(InertialImpulseContractError):
        InertialImpulseAuditResult(
            **_cg03_kwargs(impulse_residual_nms=100.0, impulse_norm_nms=1e12, conserved=True)
        )
    with pytest.raises(InertialImpulseContractError):
        InertialImpulseAuditResult(**_cg03_kwargs(impulse_norm_nms=1e12))


def test_forged_c02_27_baseline_cannot_inflate_tolerance() -> None:
    valid = evaluate_c02_27_zero_couple(
        45.0, 45.0, [0.0], observable_prediction="impact_clubhead_speed_mps"
    )
    forged_cases: list[dict[str, Any]] = [
        {"target_residual": 50.0, "baseline_target_abs": 1e12, "hits_same_target": True},
        {"baseline_target_abs": 1e12},
        {"target_residual": 50.0},
        {"max_abs_wrist_couple_nm": 0.0, "wrist_couple_series_nm": (1e-3,)},
        {"counterfactual_target": 95.0},
    ]
    for overrides in forged_cases:
        with pytest.raises(CounterfactualClassificationError):
            dataclasses.replace(valid, **overrides)


@pytest.mark.parametrize(
    "override",
    [
        {"target_atol": 1e6},
        {"target_rtol": 1.0},
        {"couple_atol_nm": 1e-3},
        {"baseline_target": True},
        {"baseline_target": float("nan")},
        {"counterfactual_target": float("inf")},
        {"wrist_couple_series_nm": ()},
        {"wrist_couple_series_nm": [0.0]},
        {"wrist_couple_series_nm": (float("nan"),)},
    ],
)
def test_forged_c02_27_unbounded_or_invalid_fields_are_rejected(override: dict[str, Any]) -> None:
    valid = evaluate_c02_27_zero_couple(
        45.0, 45.0, [0.0], observable_prediction="impact_clubhead_speed_mps"
    )
    with pytest.raises(CounterfactualClassificationError):
        dataclasses.replace(valid, **override)


@pytest.mark.parametrize(
    "override",
    [
        {"conservation_atol_nms": 1.0},
        {"conservation_rtol": 1.0},
        {"impulse_residual_nms": True},
        {"impulse_norm_nms": float("nan")},
        {"impulse_norm_nms": -1.0},
        {"delta_l_o_nms": (0.0, 0.0)},
        {"delta_l_o_nms": (0.0, 0.0, float("inf"))},
        {"external_impulse_vectors_nms": ((0.0, 0.0, 2.5),)},
    ],
)
def test_forged_cg03_unbounded_or_invalid_fields_are_rejected(override: dict[str, Any]) -> None:
    with pytest.raises(InertialImpulseContractError):
        InertialImpulseAuditResult(**_cg03_kwargs(**override))


@pytest.mark.parametrize(
    "override",
    [{"atol": 1e-2}, {"rtol": 1e-2}, {"couple_atol_nm": 1e-5}],
)
def test_c02_27_evaluator_caps_tolerances(override: dict[str, Any]) -> None:
    with pytest.raises(PreCoercionNumericError):
        evaluate_c02_27_zero_couple(**{**_C02_BASE, **override})


@pytest.mark.parametrize("override", [{"atol_nms": 1e-5}, {"rtol": 10.0}])
def test_cg03_evaluator_caps_tolerances(override: dict[str, Any]) -> None:
    with pytest.raises(PreCoercionNumericError):
        evaluate_cg03_angular_impulse(**{**_CG03_BASE, **override})


def test_cg03_rejects_fictitious_impulse_sources() -> None:
    with pytest.raises(InertialImpulseContractError):
        evaluate_cg03_angular_impulse(
            "inertial_origin_O",
            True,
            [0.0, 0.0, 2.0],
            {
                "grip": [0.0, 0.0, 0.0],
                "gravity": [0.0, 0.0, 0.0],
                "fictitious_centrifugal": [0.0, 0.0, 2.0],
            },
        )
    with pytest.raises(InertialImpulseContractError):
        InertialImpulseAuditResult(
            **_cg03_kwargs(
                impulse_sources=("fictitious_centrifugal", "gravity", "grip"),
                external_impulse_vectors_nms=((0.0, 0.0, 0.0),) * 3,
            )
        )


def test_cg03_accepts_aero_as_an_external_source() -> None:
    result = evaluate_cg03_angular_impulse(
        "inertial_origin_O",
        True,
        [0.0, 0.0, 2.0],
        {"grip": [0.0, 0.0, 2.0], "gravity": [0.0, 0.0, -0.5], "aero": [0.0, 0.0, 0.5]},
    )
    assert result.conserved is True
    assert result.impulse_sources == ("aero", "gravity", "grip")
    assert InertialImpulseAuditResult(**dataclasses.asdict(result)) == result


# ---------------------------------------------------------------------------
# Grok review 6424741593 (P0-2): the two exact forged constructions.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("sources", "match"),
    [(("grip", "gravity"), "sorted"), (("gravity", "grip"), "bind to evaluator inputs")],
)
def test_review_6424741593_forged_cg03_norm_inflation_is_rejected(
    sources: tuple[str, ...], match: str
) -> None:
    with pytest.raises(InertialImpulseContractError, match=match):
        InertialImpulseAuditResult(
            claim_id="CG-03",
            reference_point_id="inertial_origin_O",
            impulse_sources=sources,
            impulse_residual_nms=100.0,
            impulse_norm_nms=1e12,
            conservation_atol_nms=1e-12,
            conservation_rtol=1e-9,
            conserved=True,
            segment_peak_proxy_rejected=False,
            non_identifiable_proxy=False,
        )


def test_review_6424741593_forged_c02_27_baseline_inflation_is_rejected() -> None:
    with pytest.raises(CounterfactualClassificationError, match="bind to evaluator inputs"):
        ZeroCoupleAuditResult(
            claim_id="C02-27",
            verdict="Contradicted",
            hits_same_target=True,
            wrist_couple_necessary=False,
            target_residual=50.0,
            max_abs_wrist_couple_nm=0.0,
            unfalsifiable_feel_only=False,
            feasible=True,
            baseline_target_abs=1e12,
            target_atol=1e-9,
            target_rtol=1e-9,
            couple_atol_nm=1e-12,
        )
