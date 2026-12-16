"""Boolean values must never be read as metres, newtons or tolerances (#5968).

``numpy`` and ``float()`` turn ``True`` into ``1.0``, so a bool wrench, point,
polygon, ``min_fz_n`` or ``tol_m`` silently passed the GRF contracts.
"""

from __future__ import annotations

import numpy as np
import pytest

from src.affinedrift.grf.cop_bounds import (
    GRFContractError,
    InvalidSupportPolygonError,
    assert_cop_in_support_polygon,
    assert_grf_trajectory_valid,
    compute_cop,
    signed_distance_to_convex_polygon,
)

SQUARE = np.array([[-0.3, -0.15], [0.3, -0.15], [0.3, 0.15], [-0.3, 0.15]])
WRENCH = np.array([0.0, 0.0, 800.0, 0.0, 0.0, 0.0])
BOOL_WRENCH = np.array([False, False, True, False, False, False])
OBJECT_BOOL_WRENCH = np.array([0, 0, True, 0, 0, 0], dtype=object)


@pytest.mark.parametrize("bad", [BOOL_WRENCH, OBJECT_BOOL_WRENCH, list(BOOL_WRENCH)])
def test_bool_wrench_is_rejected(bad: object) -> None:
    with pytest.raises(GRFContractError):
        compute_cop(bad)  # type: ignore[arg-type]


def test_bool_point_is_rejected() -> None:
    with pytest.raises(GRFContractError):
        signed_distance_to_convex_polygon(np.array([True, False]), SQUARE)


def test_bool_polygon_is_rejected() -> None:
    bad = np.array([[True, False], [False, False], [False, True]])
    with pytest.raises(InvalidSupportPolygonError):
        signed_distance_to_convex_polygon(np.array([0.0, 0.0]), bad)


def test_bool_trajectory_is_rejected() -> None:
    with pytest.raises(GRFContractError):
        assert_grf_trajectory_valid(BOOL_WRENCH.reshape(1, 6), SQUARE)


@pytest.mark.parametrize("flag", [True, np.True_])
def test_bool_min_fz_is_rejected(flag: object) -> None:
    with pytest.raises(GRFContractError):
        compute_cop(WRENCH, min_fz_n=flag)  # type: ignore[arg-type]


@pytest.mark.parametrize("flag", [True, False, np.True_])
def test_bool_tolerance_is_rejected(flag: object) -> None:
    with pytest.raises(GRFContractError):
        assert_cop_in_support_polygon(WRENCH, SQUARE, tol_m=flag)  # type: ignore[arg-type]


def test_real_numeric_inputs_still_pass() -> None:
    assert assert_cop_in_support_polygon(WRENCH, SQUARE, min_fz_n=1.0, tol_m=0.0).margin_m > 0.0
    int_wrench = np.array([0, 0, 800, 0, 0, 0])
    assert compute_cop(int_wrench).tolist() == [-0.0, 0.0]
