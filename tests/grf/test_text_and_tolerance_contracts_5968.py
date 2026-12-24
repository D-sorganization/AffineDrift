"""GRF gates refuse text-typed numbers and gate-disabling tolerances (#5968).

``np.array(value, dtype=float64)`` parses strings, so a wrench read from CSV
or JSON without conversion used to pass every one-sided check as if it were
measured data. The CoP and wrench-split gates also took any finite tolerance,
so one keyword could switch the check off while it still reported a pass.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pytest

from src.affinedrift.grf import (
    GRFContractError,
    InvalidSupportPolygonError,
    SupportPolygonBoundsError,
    assert_cop_in_support_polygon,
    assert_grf_trajectory_valid,
    compute_cop,
    signed_distance_to_convex_polygon,
    two_foot_support_polygon,
)
from src.affinedrift.grf.cop_bounds import MAX_TOL_M
from src.affinedrift.grf.friction_cone import check_friction_cone
from src.affinedrift.grf.wrench_split import MAX_CLOSURE_ATOL, check_wrench_split

WRENCH = [1.0, 0.0, 100.0, 0.0, 0.0, 0.0]
SQUARE = [[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5], [-0.5, 0.5]]
LEFT_FOOT = [[0.0, 0.0], [0.1, 0.0], [0.1, 0.26], [0.0, 0.26]]
RIGHT_FOOT = [[0.4, 0.0], [0.5, 0.0], [0.5, 0.26], [0.4, 0.26]]
TOTAL = [0.0, 0.0, 700.0, 0.0, 0.0, 0.0]
LEFT = [0.0, 0.0, 300.0, 0.0, 0.0, 0.0]
RIGHT = [0.0, 0.0, 400.0, 0.0, 0.0, 0.0]


def _as_text(values: list[float]) -> list[str]:
    return [repr(v) for v in values]


def _one_text_entry(values: list[float]) -> list[object]:
    mixed: list[object] = list(values)
    mixed[-1] = repr(values[-1])
    return mixed


TEXT_FORMS: list[tuple[str, Callable[[list[float]], object]]] = [
    ("list-of-str", _as_text),
    ("one-str-entry", _one_text_entry),
    ("unicode-array", lambda v: np.array(_as_text(v))),
    ("bytes-array", lambda v: np.array([repr(x).encode() for x in v])),
    ("object-array", lambda v: np.array(_one_text_entry(v), dtype=object)),
]
text_form = pytest.mark.parametrize(
    "form", [f for _, f in TEXT_FORMS], ids=[n for n, _ in TEXT_FORMS]
)


@text_form
def test_text_wrench_is_refused_by_every_gate(form: Callable[[list[float]], object]) -> None:
    text_wrench = form(WRENCH)
    with pytest.raises(GRFContractError, match="text"):
        compute_cop(text_wrench)  # type: ignore[arg-type]
    with pytest.raises(GRFContractError, match="text"):
        assert_cop_in_support_polygon(text_wrench, SQUARE)  # type: ignore[arg-type]
    with pytest.raises(GRFContractError, match="text"):
        check_friction_cone(text_wrench, 0.3)  # type: ignore[arg-type]


@text_form
def test_text_polygon_or_point_is_refused(form: Callable[[list[float]], object]) -> None:
    text_polygon = [form(vertex) for vertex in SQUARE]
    with pytest.raises(InvalidSupportPolygonError, match="text"):
        assert_cop_in_support_polygon(WRENCH, text_polygon)  # type: ignore[arg-type]
    with pytest.raises(GRFContractError, match="text"):
        signed_distance_to_convex_polygon(form([0.0, 0.0]), SQUARE)  # type: ignore[arg-type]
    with pytest.raises(InvalidSupportPolygonError, match="text"):
        two_foot_support_polygon([form(v) for v in LEFT_FOOT], RIGHT_FOOT)


@text_form
def test_text_trajectory_is_refused(form: Callable[[list[float]], object]) -> None:
    with pytest.raises(GRFContractError, match="text"):
        assert_grf_trajectory_valid([form(WRENCH), form(WRENCH)], SQUARE)  # type: ignore[arg-type]


@text_form
@pytest.mark.parametrize("slot", ["total", "left", "right"])
def test_text_wrench_split_is_refused(form: Callable[[list[float]], object], slot: str) -> None:
    wrenches: dict[str, object] = {"total": TOTAL, "left": LEFT, "right": RIGHT}
    wrenches[slot] = form(wrenches[slot])  # type: ignore[arg-type]
    with pytest.raises(GRFContractError, match=f"{slot} must be numeric, not text"):
        check_wrench_split(**wrenches)  # type: ignore[arg-type]


@pytest.mark.parametrize("raw", ["100.0", b"100.0", bytearray(b"\x00" * 6)])
def test_bare_text_or_byte_buffer_is_not_a_wrench(raw: object) -> None:
    with pytest.raises(GRFContractError, match="text"):
        compute_cop(raw)  # type: ignore[arg-type]
    with pytest.raises(GRFContractError, match="text"):
        check_wrench_split(raw, LEFT, RIGHT)


@pytest.mark.parametrize("text", ["1e-6", b"1e-6"])
def test_text_scalar_thresholds_are_refused(text: object) -> None:
    with pytest.raises(GRFContractError, match="min_fz_n must be a real number"):
        compute_cop(WRENCH, min_fz_n=text)  # type: ignore[arg-type]
    with pytest.raises(GRFContractError, match="min_fz_n must be a real number"):
        assert_cop_in_support_polygon(WRENCH, SQUARE, min_fz_n=text)  # type: ignore[arg-type]
    with pytest.raises(GRFContractError, match="tol_m must be a real number"):
        assert_cop_in_support_polygon(WRENCH, SQUARE, tol_m=text)  # type: ignore[arg-type]


@pytest.mark.parametrize("value", [np.float64(1e-6), np.float32(1e-6), np.int64(1), 1, 1e-6])
def test_real_scalar_thresholds_stay_accepted(value: object) -> None:
    assert compute_cop(WRENCH, min_fz_n=value).shape == (2,)  # type: ignore[arg-type]


def test_numeric_inputs_of_every_real_dtype_stay_accepted() -> None:
    for dtype in (np.float32, np.float64, np.int64):
        wrench = np.array(WRENCH, dtype=dtype)
        assert assert_cop_in_support_polygon(wrench, np.array(SQUARE) * dtype(2)).margin_m > 0.0
        assert check_friction_cone(wrench, 0.3).margin_n > 0.0
    split = check_wrench_split(tuple(TOTAL), np.array(LEFT, dtype=np.int64), RIGHT)
    assert split.left_fz_fraction + split.right_fz_fraction == pytest.approx(1.0)


def test_cop_tolerance_cannot_switch_the_support_gate_off() -> None:
    # CoP = (-My/Fz, Mx/Fz) = (49.5, 0): 49 m outside a 1 m square.
    far_outside = [0.0, 0.0, 100.0, 0.0, -4950.0, 0.0]
    with pytest.raises(GRFContractError, match="tol_m must be <= "):
        assert_cop_in_support_polygon(far_outside, SQUARE, tol_m=1e6)
    with pytest.raises(GRFContractError, match="tol_m must be <= "):
        assert_grf_trajectory_valid([far_outside], SQUARE, tol_m=1e6)
    with pytest.raises(SupportPolygonBoundsError):
        assert_cop_in_support_polygon(far_outside, SQUARE, tol_m=MAX_TOL_M)


def test_cop_tolerance_bound_is_inclusive_and_tight() -> None:
    assert MAX_TOL_M == 1e-3
    on_edge_plus = [0.0, 0.0, 100.0, 0.0, -(0.5 + 0.9 * MAX_TOL_M) * 100.0, 0.0]
    result = assert_cop_in_support_polygon(on_edge_plus, SQUARE, tol_m=MAX_TOL_M)
    assert result.margin_m == pytest.approx(-0.9 * MAX_TOL_M)
    with pytest.raises(GRFContractError, match="tol_m must be <= "):
        assert_cop_in_support_polygon(on_edge_plus, SQUARE, tol_m=np.nextafter(MAX_TOL_M, 1.0))


def test_closure_tolerance_cannot_switch_the_split_gate_off() -> None:
    # 500 N of the total is carried by neither foot: Fz fractions sum to 2/7.
    unclosed = [0.0, 0.0, 100.0, 0.0, 0.0, 0.0]
    with pytest.raises(GRFContractError, match="atol must be <= "):
        check_wrench_split(TOTAL, unclosed, unclosed, atol=1e9)
    with pytest.raises(GRFContractError, match="closure residual"):
        check_wrench_split(TOTAL, unclosed, unclosed, atol=MAX_CLOSURE_ATOL)


def test_closure_tolerance_bound_is_inclusive_and_tight() -> None:
    assert MAX_CLOSURE_ATOL == 1.0
    nudged = [0.0, 0.0, 399.5, 0.0, 0.0, 0.0]
    split = check_wrench_split(TOTAL, LEFT, nudged, atol=MAX_CLOSURE_ATOL)
    assert split.residual_norm == pytest.approx(0.5)
    with pytest.raises(GRFContractError, match="atol must be <= "):
        check_wrench_split(TOTAL, LEFT, nudged, atol=np.nextafter(MAX_CLOSURE_ATOL, 2.0))
