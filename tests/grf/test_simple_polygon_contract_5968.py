"""Support polygons must be simple, not merely locally convex (#5968).

Both polygon validators checked that every turn has the same sign, which a
pentagram or a square traced twice also satisfies: each winds around its
centre twice. The article says non-convex polygons raise, so these must too.
"""

from __future__ import annotations

import numpy as np
import pytest

from scripts.grf_observability.single_plate_detector_asymmetry import (
    SupportPolygonContractError,
    evaluate_physical_feasibility,
)
from src.affinedrift.grf import (
    InvalidSupportPolygonError,
    assert_cop_in_support_polygon,
    assert_grf_trajectory_valid,
    signed_distance_to_convex_polygon,
    two_foot_support_polygon,
)

SQUARE = np.array([[0.5, 0.5], [-0.5, 0.5], [-0.5, -0.5], [0.5, -0.5]], dtype=np.float64)
_ANGLES = 2.0 * np.pi * np.arange(5) / 5.0
PENTAGON = 0.1 * np.column_stack([np.cos(_ANGLES), np.sin(_ANGLES)])
SELF_CROSSING = {
    "pentagram": PENTAGON[[0, 2, 4, 1, 3]],
    "square-traced-twice": np.vstack([SQUARE, SQUARE]),
    "pentagon-traced-three-times": np.vstack([PENTAGON] * 3),
}
WRENCH = np.array([0.0, 0.0, 700.0, 0.0, 0.0, 0.0], dtype=np.float64)


@pytest.fixture(params=sorted(SELF_CROSSING))
def polygon(request: pytest.FixtureRequest) -> np.ndarray:
    return SELF_CROSSING[request.param]


@pytest.mark.parametrize("reverse", [False, True])
def test_signed_distance_refuses_a_self_crossing_polygon(
    polygon: np.ndarray, reverse: bool
) -> None:
    vertices = polygon[::-1] if reverse else polygon
    with pytest.raises(InvalidSupportPolygonError, match="winds around itself"):
        signed_distance_to_convex_polygon(np.zeros(2), vertices)


def test_cop_gates_refuse_a_self_crossing_polygon(polygon: np.ndarray) -> None:
    with pytest.raises(InvalidSupportPolygonError, match="winds around itself"):
        assert_cop_in_support_polygon(WRENCH, polygon)
    with pytest.raises(InvalidSupportPolygonError, match="winds around itself"):
        assert_grf_trajectory_valid(WRENCH[None, :], polygon)


def test_detector_feasibility_refuses_a_self_crossing_hull(polygon: np.ndarray) -> None:
    with pytest.raises(SupportPolygonContractError, match="winds around itself"):
        evaluate_physical_feasibility(WRENCH, polygon, mu_friction=0.3)


@pytest.mark.parametrize("vertices", [SQUARE, SQUARE[::-1], PENTAGON, PENTAGON[::-1]])
def test_simple_convex_polygons_are_still_accepted(vertices: np.ndarray) -> None:
    assert signed_distance_to_convex_polygon(np.zeros(2), vertices) > 0.0
    assert assert_cop_in_support_polygon(WRENCH, vertices).margin_m > 0.0


def test_simple_ccw_hull_still_passes_the_detector() -> None:
    report = evaluate_physical_feasibility(WRENCH, SQUARE, mu_friction=0.3)
    assert report.cop_inside and not report.detected


def test_two_foot_hull_is_still_built() -> None:
    hull = two_foot_support_polygon(SQUARE + [1.0, 0.0], SQUARE - [1.0, 0.0])
    assert signed_distance_to_convex_polygon(np.zeros(2), hull) > 0.0
