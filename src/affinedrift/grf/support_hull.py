"""Two-foot support region for the GRF centre-of-pressure gate (#5968).

With both feet loaded, the centre of pressure of the combined ground wrench lies
in the convex hull of the two foot patches. Checking it against one foot alone
rejects every valid double-support wrench whose CoP is between the feet.

SI units (m); frame as in :mod:`cop_bounds` (ground plane z = 0).
"""

from __future__ import annotations

import math

import numpy as np

from .cop_bounds import (
    FloatArray,
    InvalidSupportPolygonError,
    _as_float64,
    _validated_polygon_ccw,
)

_MIN_FOOT_VERTICES = 3


def _foot_points(foot_xy: object, name: str) -> FloatArray:
    """Validate one foot patch as a finite ``(N, 2)`` vertex array."""
    pts = _as_float64(foot_xy, name, InvalidSupportPolygonError)
    if pts.ndim != 2 or pts.shape[1] != 2 or pts.shape[0] < _MIN_FOOT_VERTICES:
        raise InvalidSupportPolygonError(
            f"{name} must have shape (N, 2) with N >= {_MIN_FOOT_VERTICES}, got {pts.shape}"
        )
    return pts


def _turn(o: FloatArray, a: FloatArray, b: FloatArray) -> float:
    """Twice the signed area of triangle (o, a, b); > 0 for a left turn."""
    cross = (float(a[0]) - float(o[0])) * (float(b[1]) - float(o[1])) - (
        float(a[1]) - float(o[1])
    ) * (float(b[0]) - float(o[0]))
    if not math.isfinite(cross):
        raise InvalidSupportPolygonError("polygon geometry overflows float64")
    return cross


def _half_hull(points: list[FloatArray]) -> list[FloatArray]:
    """One chain of Andrew's monotone-chain hull; collinear points are dropped."""
    chain: list[FloatArray] = []
    for p in points:
        while len(chain) >= 2 and _turn(chain[-2], chain[-1], p) <= 0.0:
            chain.pop()
        chain.append(p)
    return chain


def two_foot_support_polygon(left_xy: object, right_xy: object) -> FloatArray:
    """Counter-clockwise convex hull of both foot patches, validated for the CoP gate.

    Interior and collinear vertices are dropped. The result is order-independent in
    its arguments. Raises :class:`InvalidSupportPolygonError` for a non-finite or
    mis-shaped foot, or a union with no area (all vertices collinear).
    """
    union = np.vstack([_foot_points(left_xy, "left_xy"), _foot_points(right_xy, "right_xy")])
    ordered = np.unique(union, axis=0)  # lexicographic sort, duplicates removed
    points = [row for row in ordered]
    lower = _half_hull(points)
    upper = _half_hull(points[::-1])
    hull = np.array(lower[:-1] + upper[:-1], dtype=np.float64)
    return _validated_polygon_ccw(hull)
