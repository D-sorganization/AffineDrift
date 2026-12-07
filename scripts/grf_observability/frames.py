"""Wrench transport and input contracts for two full-wrench feet."""

from __future__ import annotations

import sympy as sp

from scripts.grf_observability.constants import (
    CONFIGURATIONS,
    FEET,
    FOOT_LEAD,
    FRAME_PLANAR,
    FRAMES,
    LEAD_POSITION,
    TRAIL_POSITION,
)

Point = tuple[sp.Expr, sp.Expr, sp.Expr]


def require_frame(frame: str) -> str:
    """Reject an unknown spatial frame before any matrix is built."""
    if frame not in FRAMES:
        raise ValueError(f"frame must be one of {FRAMES}, got {frame!r}")
    return frame


def require_configuration(configuration: str) -> str:
    """Reject an unknown plate configuration."""
    if configuration not in CONFIGURATIONS:
        raise ValueError(f"configuration must be one of {CONFIGURATIONS}, got {configuration!r}")
    return configuration


def require_foot(foot: str) -> str:
    """Reject an unknown plate foot. The message names the plate choice."""
    if foot not in FEET:
        raise ValueError(f"plate foot must be one of {FEET}, got {foot!r}")
    return foot


def foot_point(foot: str) -> Point:
    """Return the foot-centre coordinates of ``lead`` or ``trail``."""
    if require_foot(foot) == FOOT_LEAD:
        return LEAD_POSITION
    return TRAIL_POSITION


def lever_arm(point: Point, origin: Point) -> Point:
    """Vector from ``origin`` to ``point``."""
    return (point[0] - origin[0], point[1] - origin[1], point[2] - origin[2])


def transport(point: Point, frame: str) -> sp.Matrix:
    """Map a foot wrench to the wrench about ``point``'s reference origin.

    Preconditions: ``frame`` is ``3d`` or ``planar``. The planar map uses
    ``(x, z)`` and returns a 3×3 matrix; the spatial map returns 6×6.
    Postcondition: the matrix is unipotent, hence invertible.
    """
    if require_frame(frame) == FRAME_PLANAR:
        return _planar_transport(point)
    return _spatial_transport(point)


def _spatial_transport(point: Point) -> sp.Matrix:
    px_m, py_m, pz_m = point
    mapped = sp.eye(6)
    mapped[3, 1] = -pz_m
    mapped[3, 2] = py_m
    mapped[4, 0] = pz_m
    mapped[4, 2] = -px_m
    mapped[5, 0] = -py_m
    mapped[5, 1] = px_m
    return mapped


def _planar_transport(point: Point) -> sp.Matrix:
    px_m, _py_m, pz_m = point
    return sp.Matrix([[1, 0, 0], [0, 1, 0], [pz_m, -px_m, 1]])
