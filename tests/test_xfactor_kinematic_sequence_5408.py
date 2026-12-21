from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
import pytest

from src.tools.xfactor_kinematic_sequence_5408 import (
    XFactorContractError,
    build_synthetic_swing_rotations,
    compute_cheetham_stretch,
    compute_xfactor_stretch_rate,
    evaluate_xfactor_variants,
    validate_kinematic_sequence_peaks,
)

MODULE_PATH = Path("src/tools/xfactor_kinematic_sequence_5408.py")


def test_xfactor_variants_agree_on_pure_yaw_and_diverge_in_3d() -> None:
    R_p0, R_t0 = build_synthetic_swing_rotations(
        pelvis_zyx_deg=(-45.0, 0.0, 0.0), thorax_zyx_deg=(-90.0, 0.0, 0.0)
    )
    pure = evaluate_xfactor_variants(R_p0, R_t0)
    for key in (
        "transverse_2d_deg",
        "cardan_zyx_deg",
        "cardan_xyz_deg",
        "vector_projected_deg",
        "helical_axial_deg",
    ):
        assert pure[key] == pytest.approx(-45.0, abs=1e-12)

    R_p, R_t = build_synthetic_swing_rotations(
        pelvis_zyx_deg=(-45.0, 20.0, 5.0), thorax_zyx_deg=(-90.0, 35.0, 25.0)
    )
    div = evaluate_xfactor_variants(R_p, R_t)
    assert div["transverse_2d_deg"] == pytest.approx(-58.260067, abs=1e-5)
    assert div["cardan_zyx_deg"] == pytest.approx(-39.330793, abs=1e-5)
    assert div["cardan_xyz_deg"] == pytest.approx(-41.052466, abs=1e-5)
    assert div["vector_projected_deg"] == pytest.approx(-51.106290, abs=1e-5)
    assert div["helical_axial_deg"] == pytest.approx(-43.008903, abs=1e-5)
    assert abs(div["transverse_2d_deg"] - div["cardan_zyx_deg"]) > 15.0


def test_cheetham_stretch_vs_stretch_rate_units_and_dt() -> None:
    xf = np.array([0.0, 45.0, 52.0, 40.0, 10.0], dtype=np.float64)
    stretch = compute_cheetham_stretch(xf, anchor_idx=1, peak_idx=2, unit="deg")
    assert stretch.delta_deg == pytest.approx(7.0, abs=1e-12)
    assert stretch.unit == "deg"

    rate = compute_xfactor_stretch_rate(xf, dt_s=0.05, unit="deg/s")
    assert rate.unit == "deg/s"
    assert rate.peak_rate_deg_s == pytest.approx(900.0, abs=1e-12)

    with pytest.raises(XFactorContractError):
        compute_cheetham_stretch(xf, anchor_idx=1, peak_idx=2, unit="deg/s")
    with pytest.raises(XFactorContractError):
        compute_xfactor_stretch_rate(xf, dt_s=0.05, unit="deg")
    for bad_dt in (0.0, -0.01, True, float("nan"), float("inf"), None, "0.05"):
        with pytest.raises(XFactorContractError):
            compute_xfactor_stretch_rate(xf, dt_s=bad_dt, unit="deg/s")  # type: ignore[arg-type]


def test_kinematic_sequence_requires_matching_velocity_component() -> None:
    t = np.array([0.0, 0.1, 0.2, 0.3, 0.4], dtype=np.float64)
    omega = {
        "pelvis": np.array(
            [[0, 0, 1], [0, 0, 8], [0, 0, 4], [0, 0, 2], [0, 0, 1]], dtype=np.float64
        ),
        "thorax": np.array(
            [[0, 0, 1], [0, 0, 5], [0, 0, 12], [0, 0, 6], [0, 0, 2]], dtype=np.float64
        ),
        "lead_arm": np.array(
            [[0, 0, 1], [0, 0, 3], [0, 0, 7], [0, 0, 18], [0, 0, 5]], dtype=np.float64
        ),
        "club": np.array(
            [[0, 0, 1], [0, 0, 2], [0, 0, 5], [0, 0, 10], [0, 0, 30]], dtype=np.float64
        ),
    }
    res = validate_kinematic_sequence_peaks(
        omega, t, component_kind="world_z", declared_component="world_z"
    )
    assert res.is_proximal_to_distal is True
    assert res.peak_times_s["pelvis"] == pytest.approx(0.1, abs=1e-12)
    assert res.peak_times_s["club"] == pytest.approx(0.4, abs=1e-12)

    for bad_kind, bad_decl in (
        ("world_z", "euclidean_norm"),
        ("undeclared", "undeclared"),
        (None, "world_z"),
        ("world_z", ""),
    ):
        with pytest.raises(XFactorContractError):
            validate_kinematic_sequence_peaks(
                omega, t, component_kind=bad_kind, declared_component=bad_decl  # type: ignore[arg-type]
            )


@pytest.mark.parametrize(
    "bad_val", [True, np.bool_(False), np.nan, np.inf, -np.inf, 1 + 2j, "45.0", None]
)
def test_pre_coercion_rejects_bool_nan_inf_complex_wrong_type(bad_val: object) -> None:
    with pytest.raises(XFactorContractError):
        build_synthetic_swing_rotations(
            pelvis_zyx_deg=(bad_val, 0.0, 0.0),  # type: ignore[arg-type]
            thorax_zyx_deg=(-90.0, 0.0, 0.0),
        )


def test_rejects_improper_so3_and_out_of_range_indices() -> None:
    R_reflect = np.diag([1.0, 1.0, -1.0])
    with pytest.raises(XFactorContractError):
        evaluate_xfactor_variants(R_reflect, np.eye(3))

    xf = np.array([0.0, 45.0, 50.0], dtype=np.float64)
    for a, p in ((-1, 2), (2, 1), (0, 3), (True, 2)):
        with pytest.raises(XFactorContractError):
            compute_cheetham_stretch(xf, anchor_idx=a, peak_idx=p, unit="deg")


def test_module_has_zero_assert_and_zero_print_for_python_O() -> None:
    tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))
    assert not any(isinstance(n, ast.Assert) for n in ast.walk(tree))
    assert not any(
        isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print"
        for n in ast.walk(tree)
    )


def test_module_clears_ci_docstring_gate() -> None:
    """Pin the blocking `Static checks` step: `python3 -m src.tools.code_quality_check`.

    The gate walks every ``FunctionDef`` in ``src/`` — private helpers included —
    and fails the lane on any undocumented one, which in turn reddens
    `quality-gate`.
    """
    from src.tools.code_quality.ast_analyzer import check_ast_issues

    findings = check_ast_issues(MODULE_PATH.read_text(encoding="utf-8"), MODULE_PATH)
    undocumented = sorted(msg for _, msg, _ in findings if "missing docstring" in msg.lower())
    assert undocumented == []
