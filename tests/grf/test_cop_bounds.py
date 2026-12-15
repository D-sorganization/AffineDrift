from __future__ import annotations

import numpy as np
import pytest

from src.affinedrift.grf.cop_bounds import (
    CoPCheckResult,
    GRFContractError,
    InvalidSupportPolygonError,
    SupportPolygonBoundsError,
    VerticalGRFPositivityError,
    assert_cop_in_support_polygon,
    assert_grf_trajectory_valid,
    compute_cop,
    signed_distance_to_convex_polygon,
)

STANCE_POLY_CCW = np.array(
    [[-0.30, -0.15], [0.30, -0.15], [0.30, 0.15], [-0.30, 0.15]],
    dtype=np.float64,
)


def _wrench_for_cop(cop_x: float, cop_y: float, fz: float = 800.0) -> np.ndarray:
    """Construct right-handed Z-up wrench with exact CoP=(cop_x, cop_y)."""
    mx = cop_y * fz
    my = -cop_x * fz
    return np.array([15.0, -10.0, fz, mx, my, 5.0], dtype=np.float64)


def test_compute_cop_exact_recovery_and_moment_invariant() -> None:
    w = _wrench_for_cop(0.12, -0.05, fz=750.0)
    cop = compute_cop(w)
    assert cop.dtype == np.float64
    assert cop.shape == (2,)
    np.testing.assert_allclose(cop, [0.12, -0.05], rtol=0.0, atol=1e-12)
    assert abs(cop[1] * w[2] - w[3]) <= 1e-11
    assert abs(-cop[0] * w[2] - w[4]) <= 1e-11


@pytest.mark.parametrize("bad_fz", [0.0, -1e-9, -250.0, 5e-7])
def test_vertical_grf_positivity_rejects_nonpositive(bad_fz: float) -> None:
    w = np.array([0.0, 0.0, bad_fz, 0.0, 0.0, 0.0], dtype=np.float64)
    with pytest.raises(VerticalGRFPositivityError):
        compute_cop(w, min_fz_n=1e-6)


@pytest.mark.parametrize("bad_val", [np.nan, np.inf, -np.inf])
def test_nonfinite_wrench_fails_closed(bad_val: float) -> None:
    w = _wrench_for_cop(0.0, 0.0, fz=700.0)
    w[2] = bad_val
    with pytest.raises(GRFContractError):
        assert_cop_in_support_polygon(w, STANCE_POLY_CCW)


def test_cop_interior_and_boundary_pass_with_exact_margin() -> None:
    res_center = assert_cop_in_support_polygon(_wrench_for_cop(0.0, 0.0), STANCE_POLY_CCW)
    assert isinstance(res_center, CoPCheckResult)
    assert res_center.fz_n == pytest.approx(800.0)
    assert res_center.margin_m == pytest.approx(0.15, abs=1e-12)
    res_edge = assert_cop_in_support_polygon(_wrench_for_cop(0.30, 0.0), STANCE_POLY_CCW)
    assert res_edge.margin_m == pytest.approx(0.0, abs=1e-12)


def test_cop_outside_support_polygon_raises() -> None:
    w_out = _wrench_for_cop(0.305, 0.0, fz=800.0)
    with pytest.raises(SupportPolygonBoundsError):
        assert_cop_in_support_polygon(w_out, STANCE_POLY_CCW, tol_m=1e-9)


def test_polygon_orientation_invariance_cw_vs_ccw() -> None:
    pt = np.array([0.10, -0.05], dtype=np.float64)
    d_ccw = signed_distance_to_convex_polygon(pt, STANCE_POLY_CCW)
    d_cw = signed_distance_to_convex_polygon(pt, STANCE_POLY_CCW[::-1])
    assert d_ccw == pytest.approx(0.10, abs=1e-12)
    assert d_cw == pytest.approx(d_ccw, abs=1e-12)


@pytest.mark.parametrize(
    "bad_poly",
    [
        np.array([[0.0, 0.0], [1.0, 0.0]], dtype=np.float64),
        np.array([[0.0, 0.0], [1.0, 0.0], [2.0, 0.0]], dtype=np.float64),
        np.array([[0.0, 0.0], [1.0, 0.0], [0.2, 0.2], [0.0, 1.0]], dtype=np.float64),
        np.array([[0.0, 0.0], [np.nan, 0.0], [0.0, 1.0]], dtype=np.float64),
    ],
)
def test_invalid_support_polygon_rejected(bad_poly: np.ndarray) -> None:
    with pytest.raises(InvalidSupportPolygonError):
        signed_distance_to_convex_polygon(np.array([0.1, 0.1]), bad_poly)


def test_trajectory_validation_fails_closed_with_frame_index() -> None:
    traj = np.vstack(
        [
            _wrench_for_cop(0.0, 0.0, fz=700.0),
            _wrench_for_cop(0.1, 0.05, fz=750.0),
            _wrench_for_cop(0.45, 0.0, fz=720.0),
        ]
    )
    with pytest.raises(SupportPolygonBoundsError, match=r"frame 2"):
        assert_grf_trajectory_valid(traj, STANCE_POLY_CCW)


def test_inputs_not_mutated() -> None:
    w = _wrench_for_cop(0.05, 0.02)
    poly = STANCE_POLY_CCW.copy()
    w_orig, poly_orig = w.copy(), poly.copy()
    assert_cop_in_support_polygon(w, poly)
    np.testing.assert_array_equal(w, w_orig)
    np.testing.assert_array_equal(poly, poly_orig)
