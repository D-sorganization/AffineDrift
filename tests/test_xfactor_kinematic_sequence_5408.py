from __future__ import annotations

import ast
import math
from pathlib import Path

import numpy as np
import pytest

from src.tools.xfactor_kinematic_sequence_5408 import (
    XFactorContractError,
    _helical_axial_deg,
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


def _swing_omega() -> dict[str, np.ndarray]:
    """Reference proximal-to-distal world-z angular velocities (rad/s)."""
    return {
        "pelvis": np.array([[0, 0, 1], [0, 0, 8], [0, 0, 4], [0, 0, 2], [0, 0, 1]], float),
        "thorax": np.array([[0, 0, 1], [0, 0, 5], [0, 0, 12], [0, 0, 6], [0, 0, 2]], float),
        "lead_arm": np.array([[0, 0, 1], [0, 0, 3], [0, 0, 7], [0, 0, 18], [0, 0, 5]], float),
        "club": np.array([[0, 0, 1], [0, 0, 2], [0, 0, 5], [0, 0, 10], [0, 0, 30]], float),
    }


# --- Item 1: pre-coercion representability and finite-output guards ---------


@pytest.mark.parametrize(
    "bad_series",
    [
        [0.0, True, 2.0],
        [True, False, 1.0],
        (0.0, 1.0, np.bool_(True)),
        np.array([True, False, True]),
        np.array([[True, False, False], [False, True, False], [False, False, True]]),
        [np.array([0, 0, 1]), np.array([0, 0, 1], dtype=bool)],
    ],
)
def test_bool_is_refused_as_a_number_in_every_input_shape(bad_series: object) -> None:
    """A bool is not a sample value: it is refused, not silently read as 0/1."""
    with pytest.raises(XFactorContractError, match="bool"):
        compute_cheetham_stretch(bad_series, 0, 2, unit="deg")  # type: ignore[arg-type]


def test_bool_is_refused_in_sequence_grid_and_axis_inputs() -> None:
    t = np.array([0.0, 0.1, 0.2, 0.3, 0.4], float)
    omega = _swing_omega()
    with pytest.raises(XFactorContractError, match="bool"):
        validate_kinematic_sequence_peaks(
            omega,
            [0.0, 0.1, True, 0.3, 0.4],
            component_kind="world_z",
            declared_component="world_z",
        )
    with pytest.raises(XFactorContractError, match="bool"):
        validate_kinematic_sequence_peaks(
            {
                "pelvis": [[0, 0, 1], [0, True, 2], [0, 0, 1], [0, 0, 1], [0, 0, 1]],
                "thorax": omega["thorax"],
            },
            t,
            component_kind="world_z",
            declared_component="world_z",
            segment_order=("pelvis", "thorax"),
        )
    with pytest.raises(XFactorContractError, match="bool"):
        validate_kinematic_sequence_peaks(
            omega,
            t,
            component_kind="segment_axial",
            declared_component="segment_axial",
            segment_axes={"pelvis": [True, False, False, False, False], "thorax": np.ones((5, 3))},
        )


def test_scalars_outside_the_float64_range_raise_the_contract_not_overflow_error() -> None:
    with pytest.raises(XFactorContractError):
        build_synthetic_swing_rotations((10**400, 0.0, 0.0), (-90.0, 0.0, 0.0))
    xf = np.array([0.0, 1.0, 2.0], float)
    with pytest.raises(XFactorContractError):
        compute_xfactor_stretch_rate(xf, 10**400, unit="deg/s")
    with pytest.raises(XFactorContractError):
        compute_xfactor_stretch_rate(xf, np.longdouble("1e4930"), unit="deg/s")
    with pytest.raises(XFactorContractError):
        compute_cheetham_stretch([0.0, 10**400], 0, 1, unit="deg")


@pytest.mark.filterwarnings("ignore:overflow:RuntimeWarning")
def test_stretch_and_rate_refuse_an_unrepresentable_result() -> None:
    with pytest.raises(XFactorContractError, match="finite"):
        compute_cheetham_stretch(np.array([-1e308, 1e308], float), 0, 1, unit="deg")
    with pytest.raises(XFactorContractError, match="finite"):
        compute_xfactor_stretch_rate(np.array([-1e308, 1e308], float), 1.0, unit="deg/s")
    with pytest.raises(XFactorContractError, match="finite"):
        compute_xfactor_stretch_rate(np.array([0.0, 1e300], float), 1e-20, unit="deg/s")


@pytest.mark.filterwarnings("ignore:overflow:RuntimeWarning")
def test_norm_and_axis_projection_refuse_an_unrepresentable_result() -> None:
    t = np.array([0.0, 0.1, 0.2, 0.3, 0.4], float)
    blown = np.full((5, 3), 1e308, float)
    with pytest.raises(XFactorContractError, match="finite"):
        validate_kinematic_sequence_peaks(
            {"pelvis": blown, "thorax": _swing_omega()["thorax"]},
            t,
            component_kind="euclidean_norm",
            declared_component="euclidean_norm",
            segment_order=("pelvis", "thorax"),
        )
    # An axis whose norm overflows used to normalise to zero and report a silent
    # 0.0 rad/s peak; the projection must be refused instead.
    with pytest.raises(XFactorContractError, match="finite"):
        validate_kinematic_sequence_peaks(
            {
                "pelvis": np.array([[0, 0, 1], [0, 0, 8], [0, 0, 4], [0, 0, 2], [0, 0, 1]], float),
                "thorax": _swing_omega()["thorax"],
            },
            t,
            component_kind="segment_axial",
            declared_component="segment_axial",
            segment_order=("pelvis", "thorax"),
            segment_axes={"pelvis": blown, "thorax": np.ones((5, 3), float)},
        )


# --- Item 2: pinned reporting semantics ------------------------------------


def test_cheetham_stretch_is_unwrapped_and_reports_anchor_and_peak() -> None:
    """Delta is plain sample arithmetic: no +/-360 reduction, both indices echoed."""
    wrapped = compute_cheetham_stretch(np.array([179.0, -179.0], float), 0, 1, unit="deg")
    assert wrapped.delta_deg == pytest.approx(-358.0, abs=1e-12)
    assert (wrapped.anchor_idx, wrapped.peak_idx) == (0, 1)
    assert wrapped.unit == "deg"
    forward = compute_cheetham_stretch(np.array([0.0, 45.0, 52.0], float), 0, 2, unit="deg")
    assert forward.delta_deg == pytest.approx(52.0, abs=1e-12)
    assert forward.anchor_idx == 0 and forward.peak_idx == 2


def test_cheetham_stretch_refuses_a_zero_width_window_but_allows_a_flat_one() -> None:
    with pytest.raises(XFactorContractError, match="window"):
        compute_cheetham_stretch(np.array([0.0, 45.0, 50.0], float), 1, 1, unit="deg")
    flat = compute_cheetham_stretch(np.array([45.0, 45.0, 45.0], float), 0, 2, unit="deg")
    assert flat.delta_deg == 0.0


def test_stretch_rate_window_units_and_tie_policy() -> None:
    xf = np.array([0.0, 45.0, 40.0, 85.0], float)
    rate = compute_xfactor_stretch_rate(xf, 0.5, unit="deg/s")
    assert rate.rates_deg_s == pytest.approx((90.0, -10.0, 90.0))
    assert len(rate.rates_deg_s) == len(xf) - 1
    assert rate.dt_s == 0.5
    assert rate.peak_rate_deg_s == pytest.approx(90.0)  # magnitude tie -> earliest interval
    assert compute_xfactor_stretch_rate(np.array([3.0, 3.0, 3.0], float), 0.1).rates_deg_s == (
        0.0,
        0.0,
    )


def test_sequence_refuses_a_flat_trace_instead_of_reporting_a_peak() -> None:
    t = np.array([0.0, 0.1, 0.2, 0.3, 0.4], float)
    with pytest.raises(XFactorContractError, match="flat"):
        validate_kinematic_sequence_peaks(
            {"pelvis": np.zeros((5, 3)), "thorax": np.full((5, 3), 4.0)},
            t,
            component_kind="world_z",
            declared_component="world_z",
            segment_order=("pelvis", "thorax"),
        )
    with pytest.raises(XFactorContractError, match="flat"):
        validate_kinematic_sequence_peaks(
            {"pelvis": np.ones((5, 3)), "thorax": np.ones((5, 3))},
            t,
            component_kind="euclidean_norm",
            declared_component="euclidean_norm",
            segment_order=("pelvis", "thorax"),
        )


def test_sequence_refuses_a_single_segment_ordering_claim() -> None:
    """One segment makes the ordering predicate vacuously true: that is not a pass."""
    t = np.array([0.0, 0.1, 0.2, 0.3, 0.4], float)
    with pytest.raises(XFactorContractError, match="at least 2"):
        validate_kinematic_sequence_peaks(
            {"pelvis": _swing_omega()["pelvis"]},
            t,
            component_kind="world_z",
            declared_component="world_z",
            segment_order=("pelvis",),
        )


def test_sequence_peak_is_the_largest_magnitude_with_its_sign() -> None:
    """An all-negative trace must peak on its fastest sample, not its quietest."""
    t = np.array([0.0, 0.1, 0.2, 0.3, 0.4], float)
    negative = {seg: -arr for seg, arr in _swing_omega().items()}
    res = validate_kinematic_sequence_peaks(
        negative, t, component_kind="world_z", declared_component="world_z"
    )
    assert res.peak_times_s == {"pelvis": 0.1, "thorax": 0.2, "lead_arm": 0.3, "club": 0.4}
    assert res.peak_values_rad_s["thorax"] == pytest.approx(-12.0)
    assert res.peak_values_rad_s["club"] == pytest.approx(-30.0)
    assert res.is_proximal_to_distal is True


def test_sequence_ties_pick_the_earliest_sample_and_block_ordering() -> None:
    t = np.array([0.0, 0.1, 0.2, 0.3, 0.4], float)
    tied_trace = np.array([[0, 0, 1], [0, 0, 5], [0, 0, -5], [0, 0, 2], [0, 0, 1]], float)
    res = validate_kinematic_sequence_peaks(
        {"pelvis": tied_trace, "thorax": _swing_omega()["thorax"]},
        t,
        component_kind="world_z",
        declared_component="world_z",
        segment_order=("pelvis", "thorax"),
    )
    assert res.peak_times_s["pelvis"] == pytest.approx(0.1)  # +/-5 tie -> earliest sample
    assert res.peak_values_rad_s["pelvis"] == pytest.approx(5.0)
    same = validate_kinematic_sequence_peaks(
        {"pelvis": tied_trace, "thorax": tied_trace.copy()},
        t,
        component_kind="world_z",
        declared_component="world_z",
        segment_order=("pelvis", "thorax"),
    )
    assert same.peak_times_s["pelvis"] == same.peak_times_s["thorax"]
    assert same.is_proximal_to_distal is False  # ordering is strict; a tie is not a pass


def test_sequence_peak_may_sit_on_the_window_boundary() -> None:
    t = np.array([0.0, 0.1, 0.2, 0.3, 0.4], float)
    omega = _swing_omega()
    res = validate_kinematic_sequence_peaks(
        omega, t, component_kind="world_z", declared_component="world_z"
    )
    assert res.peak_times_s["club"] == pytest.approx(0.4)  # last sample is a legal peak
    assert res.component_kind == "world_z"
    assert list(res.peak_times_s) == ["pelvis", "thorax", "lead_arm", "club"]


def test_shared_axis_array_is_normalized_before_projection() -> None:
    """One shared (N, 3) axis array: rows are normalized, so length is irrelevant."""
    t = np.array([0.0, 0.1, 0.2, 0.3, 0.4], float)
    omega = _swing_omega()
    res = validate_kinematic_sequence_peaks(
        {k: omega[k] for k in ("pelvis", "thorax")},
        t,
        component_kind="segment_axial",
        declared_component="segment_axial",
        segment_order=("pelvis", "thorax"),
        segment_axes=np.tile(np.array([0.0, 0.0, 7.0]), (5, 1)),
    )
    assert res.peak_values_rad_s == {"pelvis": 8.0, "thorax": 12.0}
    assert res.peak_times_s == {"pelvis": 0.1, "thorax": 0.2}
    assert res.is_proximal_to_distal is True


def test_ragged_and_wrong_length_inputs_are_refused_before_coercion() -> None:
    with pytest.raises(XFactorContractError):
        compute_cheetham_stretch([[0.0, 1.0], [2.0]], 0, 1, unit="deg")
    with pytest.raises(XFactorContractError):
        build_synthetic_swing_rotations(np.array([-45.0, 0.0]), np.array([-90.0, 0.0, 0.0]))


def test_angle_triples_accept_arrays_and_identical_orientations_measure_zero() -> None:
    """The ndarray branch of the angle triple is a live input shape."""
    from_array = evaluate_xfactor_variants(
        *build_synthetic_swing_rotations(np.array([-45.0, 0.0, 0.0]), np.array([-90.0, 0.0, 0.0]))
    )
    from_tuple = evaluate_xfactor_variants(
        *build_synthetic_swing_rotations((-45.0, 0.0, 0.0), (-90.0, 0.0, 0.0))
    )
    assert from_array == from_tuple
    R = build_synthetic_swing_rotations((20.0, -5.0, 3.0), (60.0, 11.0, -7.0))[1]
    assert all(v == pytest.approx(0.0, abs=1e-12) for v in evaluate_xfactor_variants(R, R).values())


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


def _rodrigues(axis: tuple[float, float, float], angle_rad: float) -> np.ndarray:
    """Build an active right-handed SO(3) rotation matrix via Rodrigues' formula."""
    unit = np.asarray(axis, dtype=np.float64)
    unit = unit / float(np.linalg.norm(unit))
    skew = np.array(
        [
            [0.0, -unit[2], unit[1]],
            [unit[2], 0.0, -unit[0]],
            [-unit[1], unit[0], 0.0],
        ],
        dtype=np.float64,
    )
    return np.eye(3) + math.sin(angle_rad) * skew + (1.0 - math.cos(angle_rad)) * (skew @ skew)


# --- Issue #6223: typed recursion failure (F1) and 180-deg helical sign (F2) -


def _cyclic_and_deep_inputs() -> list[tuple[str, object]]:
    """Build cyclic and deeply nested containers that must raise the contract error."""
    self_list: list[object] = []
    self_list.append(self_list)

    deep_list: object = 0.0
    for _ in range(500):
        deep_list = [deep_list]

    cyc_list: list[object] = []
    cyc_tuple: tuple[object, ...] = (cyc_list,)
    cyc_list.append(cyc_tuple)

    return [
        ("self-referential-list", self_list),
        ("depth-500-list", deep_list),
        ("cyclic-tuple-via-list", cyc_list),
    ]


@pytest.mark.parametrize(("label", "bad_input"), _cyclic_and_deep_inputs())
def test_cyclic_and_deep_inputs_raise_contract_error(label: str, bad_input: object) -> None:
    """F1: cyclic/deep inputs must raise XFactorContractError, never raw RecursionError."""
    with pytest.raises(XFactorContractError, match="depth"):
        compute_cheetham_stretch(bad_input, 0, 1, unit="deg")  # type: ignore[arg-type]
    with pytest.raises(XFactorContractError, match="depth"):
        compute_xfactor_stretch_rate([0.0, 1.0], dt_s=bad_input, unit="deg/s")  # type: ignore[arg-type]


def test_shared_non_cyclic_row_is_accepted() -> None:
    """F1 guard: a DAG (same list object reused) is not cyclic and stays valid."""
    row = [0.0, 0.0, 1.0]
    omega = [row, [0.0, 0.0, 5.0], row]
    t = np.array([0.0, 0.1, 0.2], dtype=np.float64)
    res = validate_kinematic_sequence_peaks(
        {"pelvis": omega, "thorax": [row, row, [0.0, 0.0, 9.0]]},  # type: ignore[dict-item]
        t,
        component_kind="world_z",
        declared_component="world_z",
        segment_order=("pelvis", "thorax"),
    )
    assert res.peak_times_s == {"pelvis": 0.1, "thorax": 0.2}
    assert res.is_proximal_to_distal is True


@pytest.mark.parametrize(
    ("axis", "expected_deg"),
    [
        ((0.0, 0.0, 1.0), 180.0),
        ((0.6, 0.0, -0.8), 144.0),
        ((0.1, 0.2, -0.97), 180.0 * (0.97 / math.sqrt(0.1**2 + 0.2**2 + 0.97**2))),
        ((0.8, 0.0, -0.6), -108.0),
        ((1.0, 0.0, -1.0), -180.0 / math.sqrt(2.0)),
        ((1.0, 0.0, 0.0), 0.0),
        ((0.0, 1.0, 0.0), 0.0),
    ],
)
def test_helical_axial_180_deg_is_canonical_for_equivalent_axes(
    axis: tuple[float, float, float], expected_deg: float
) -> None:
    """F2: at 180 deg, R(axis, pi) and R(-axis, pi) match with largest-|component| > 0."""
    neg_axis = (-axis[0], -axis[1], -axis[2])
    r_pos = _rodrigues(axis, math.pi)
    r_neg = _rodrigues(neg_axis, math.pi)
    assert _helical_axial_deg(r_pos) == pytest.approx(expected_deg, abs=1e-12)
    assert _helical_axial_deg(r_neg) == pytest.approx(expected_deg, abs=1e-12)


def test_helical_axial_180_deg_via_public_entrypoint() -> None:
    """F2: non-gimbal-locked 180-deg poses return canonical helical_axial_deg publicly."""
    for axis, expected_deg in (
        ((0.6, 0.0, -0.8), 144.0),
        ((0.1, 0.2, -0.97), 180.0 * (0.97 / math.sqrt(0.1**2 + 0.2**2 + 0.97**2))),
    ):
        neg_axis = (-axis[0], -axis[1], -axis[2])
        val_pos = evaluate_xfactor_variants(np.eye(3), _rodrigues(axis, math.pi))[
            "helical_axial_deg"
        ]
        val_neg = evaluate_xfactor_variants(np.eye(3), _rodrigues(neg_axis, math.pi))[
            "helical_axial_deg"
        ]
        assert val_pos == pytest.approx(expected_deg, abs=1e-12)
        assert val_neg == pytest.approx(expected_deg, abs=1e-12)


def test_helical_axial_pure_180_yaw_agrees_with_other_variants() -> None:
    """F2: pure 180-deg yaw yields +180.0 across all five X-factor variants."""
    r_p, r_t = build_synthetic_swing_rotations((0.0, 0.0, 0.0), (180.0, 0.0, 0.0))
    res = evaluate_xfactor_variants(r_p, r_t)
    for key in (
        "transverse_2d_deg",
        "cardan_zyx_deg",
        "cardan_xyz_deg",
        "vector_projected_deg",
        "helical_axial_deg",
    ):
        assert res[key] == pytest.approx(180.0, abs=1e-12)


def test_helical_axial_near_pi_below_threshold_keeps_skew_sign() -> None:
    """F2 guard: away from 180 deg, R(u, theta) and R(-u, theta) keep opposite signs."""
    angle = math.radians(179.9)
    axis = (0.6, 0.0, -0.8)
    neg_axis = (-0.6, 0.0, 0.8)
    val_pos = evaluate_xfactor_variants(np.eye(3), _rodrigues(axis, angle))["helical_axial_deg"]
    val_neg = evaluate_xfactor_variants(np.eye(3), _rodrigues(neg_axis, angle))["helical_axial_deg"]
    assert val_pos == pytest.approx(-179.9 * 0.8, abs=1e-10)
    assert val_neg == pytest.approx(179.9 * 0.8, abs=1e-10)
