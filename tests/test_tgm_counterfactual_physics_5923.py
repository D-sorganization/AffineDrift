"""Failing-first TDD suite for #5923 WP-2 counterfactual physics audit gate."""

from __future__ import annotations

import ast
import dataclasses
import math
import re
from pathlib import Path

import pytest

from src.tools.tgm_counterfactual_physics_5923 import (
    SCHEMA_VERSION,
    CounterfactualClassificationError,
    HoldLockViolationError,
    InertialImpulseContractError,
    PreCoercionNumericError,
    audit_counterfactual_physics_gate,
    audit_pr_hold_lock,
    canonicalize_finite_float,
    evaluate_c02_27_zero_couple,
    evaluate_cg03_angular_impulse,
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


def test_source_ast_has_no_assert_or_print() -> None:
    tree = ast.parse(SRC_PATH.read_text(encoding="utf-8"))
    assert not any(isinstance(n, ast.Assert) for n in ast.walk(tree))
    calls = [
        n.func.id
        for n in ast.walk(tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
    ]
    assert "print" not in calls
