"""Two-foot support region for the GRF CoP gate (#5968).

With both feet loaded, the centre of pressure of the combined ground wrench
lies in the convex hull of the two foot patches, not in either patch alone.
"""

from __future__ import annotations

import numpy as np
import pytest

from src.affinedrift.grf.cop_bounds import (
    GRFContractError,
    InvalidSupportPolygonError,
    SupportPolygonBoundsError,
    assert_cop_in_support_polygon,
)
from src.affinedrift.grf.support_hull import two_foot_support_polygon

LEFT = np.array([[-0.25, -0.05], [-0.10, -0.05], [-0.10, 0.15], [-0.25, 0.15]])
RIGHT = np.array([[0.10, -0.05], [0.25, -0.05], [0.25, 0.15], [0.10, 0.15]])


def _wrench(cop_x: float, cop_y: float, fz: float = 800.0) -> np.ndarray:
    return np.array([0.0, 0.0, fz, cop_y * fz, -cop_x * fz, 0.0])


def test_hull_of_two_separated_feet_is_the_bounding_rectangle_ccw() -> None:
    hull = two_foot_support_polygon(LEFT, RIGHT)
    assert hull.shape == (4, 2)
    corners = {tuple(p) for p in hull.tolist()}
    assert corners == {(-0.25, -0.05), (0.25, -0.05), (0.25, 0.15), (-0.25, 0.15)}
    x, y = hull[:, 0], hull[:, 1]
    twice_area = float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))
    assert twice_area > 0.0


def test_cop_between_the_feet_passes_only_with_the_hull() -> None:
    wrench = _wrench(0.0, 0.05)
    hull = two_foot_support_polygon(LEFT, RIGHT)
    assert assert_cop_in_support_polygon(wrench, hull).margin_m > 0.0
    with pytest.raises(SupportPolygonBoundsError):
        assert_cop_in_support_polygon(wrench, LEFT)
    with pytest.raises(SupportPolygonBoundsError):
        assert_cop_in_support_polygon(wrench, RIGHT)


def test_cop_outside_the_hull_still_fails_closed() -> None:
    hull = two_foot_support_polygon(LEFT, RIGHT)
    with pytest.raises(SupportPolygonBoundsError):
        assert_cop_in_support_polygon(_wrench(0.0, 0.30), hull)


def test_swapping_the_feet_gives_the_same_hull() -> None:
    a = two_foot_support_polygon(LEFT, RIGHT)
    b = two_foot_support_polygon(RIGHT, LEFT)
    np.testing.assert_array_equal(a, b)


def test_interior_and_collinear_points_are_dropped_from_the_hull() -> None:
    left = np.vstack([LEFT, [[-0.175, 0.05]]])  # interior point of the left foot
    right = np.vstack([RIGHT, [[0.175, -0.05]]])  # collinear on the right bottom edge
    hull = two_foot_support_polygon(left, right)
    assert hull.shape == (4, 2)
    assert assert_cop_in_support_polygon(_wrench(0.0, 0.05), hull).margin_m > 0.0


@pytest.mark.parametrize(
    "bad",
    [
        np.array([[0.0, 0.0], [1.0, 0.0]]),  # too few vertices
        np.array([[0.0, 0.0, 0.0]] * 3),  # wrong width
        np.array([[0.0, 0.0], [np.nan, 0.0], [1.0, 1.0]]),
        np.array([[0.0, 0.0], [np.inf, 0.0], [1.0, 1.0]]),
        np.array([[True, False], [False, True], [True, True]]),  # bool dtype is not metres
        np.array([[True, False], [False, True], [True, True]], dtype=object),
        [[True, False], [False, True], [True, True]],
        "not-an-array",
    ],
)
def test_malformed_foot_fails_closed(bad: object) -> None:
    with pytest.raises(GRFContractError):
        two_foot_support_polygon(bad, RIGHT)  # type: ignore[arg-type]
    with pytest.raises(GRFContractError):
        two_foot_support_polygon(LEFT, bad)  # type: ignore[arg-type]


def test_degenerate_collinear_union_is_rejected() -> None:
    line_a = np.array([[0.0, 0.0], [1.0, 0.0], [2.0, 0.0]])
    line_b = np.array([[3.0, 0.0], [4.0, 0.0], [5.0, 0.0]])
    with pytest.raises(InvalidSupportPolygonError):
        two_foot_support_polygon(line_a, line_b)
