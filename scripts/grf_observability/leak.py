"""One-foot inference: the open foot absorbs the whole-body residual.

A plate under one foot spends its six channels determining that foot. The
other foot is whatever whole-body Newton-Euler still requires. Mocap error,
an inertia residual, and a plate-to-lab registration error therefore land
entirely on the unmeasured foot. The plate reading itself is not adjusted.

Article: @tbl-grf-headline and @sec-counts in
``articles/grf-observability-and-loop-decoupling.qmd``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import sympy as sp

from scripts.grf_observability.constants import (
    FOOT_LEAD,
    FOOT_TRAIL,
    FRAME_3D,
    FRICTION_MU,
    HALF_LENGTH_M,
    HALF_WIDTH_M,
    INERTIA_RESIDUAL,
    LEAD_WRENCH,
    MOCAP_SHIFT,
    REGISTRATION_COS,
    REGISTRATION_SIN,
    RESIDUALS,
    TRAIL_WRENCH,
)
from scripts.grf_observability.frames import foot_point, require_foot, transport
from scripts.grf_observability.models import ClosureProblem

Point = tuple[sp.Expr, sp.Expr, sp.Expr]


@dataclass(frozen=True)
class _PureSolve:
    plate: str
    open_foot: str
    plate_at: Point
    open_at: Point
    measured: sp.Matrix
    delta: sp.Matrix


@dataclass(frozen=True)
class _Perturbed:
    plate: str
    open_foot: str
    measured_at: Point
    inferred_at: Point
    registered: sp.Matrix


def foot_position(foot: str) -> tuple[float, float, float]:
    """Foot centre in metres, as floats of the exact scene coordinates."""
    return _point_floats(foot_point(foot))


def true_wrench(foot: str) -> tuple[float, ...]:
    """Feasible manufactured wrench of one foot, about its own centre."""
    return _floats(_wrench(require_foot(foot)))


def residual_vector(name: str) -> tuple[float, ...]:
    """Whole-body residual added to the Newton-Euler wrench."""
    return _floats(_residual(name))


def plate_reading(plate_under: str, residual_name: str) -> tuple[float, ...]:
    """Plate channel used by the pure residual study: the true foot wrench."""
    _residual(residual_name)
    return true_wrench(plate_under)


def infer_unmeasured(plate_under: str, residual_name: str) -> tuple[float, ...]:
    """Infer the open foot when the only error is a Newton-Euler residual."""
    plate = require_foot(plate_under)
    open_foot = _other(plate)
    inferred = _infer(
        _PureSolve(
            plate,
            open_foot,
            foot_point(plate),
            foot_point(open_foot),
            _wrench(plate),
            _residual(residual_name),
        )
    )
    return _floats(inferred)


def residual_transfers_exactly(plate_under: str) -> bool:
    """True when the vertical residual is reproduced exactly on the open foot."""
    return open_foot_carries_residual(plate_under, "vertical")


def open_foot_carries_residual(plate_under: str, residual_name: str) -> bool:
    """True when ``residual_name`` is reproduced exactly on the open foot."""
    plate = require_foot(plate_under)
    open_foot = _other(plate)
    delta = _residual(residual_name)
    inferred = _infer(
        _PureSolve(
            plate,
            open_foot,
            foot_point(plate),
            foot_point(open_foot),
            _wrench(plate),
            delta,
        )
    )
    carried = transport(foot_point(open_foot), FRAME_3D) * (inferred - _wrench(open_foot))
    return carried == delta


def closure_problem(plate_under: str) -> ClosureProblem:
    """Mocap, inertia, and registration errors, closed on the open foot only."""
    plate = require_foot(plate_under)
    open_foot = _other(plate)
    measured_at = _shifted(foot_point(plate))
    inferred_at = _shifted(foot_point(open_foot))
    registered = _register(_wrench(plate))
    problem = _Perturbed(plate, open_foot, measured_at, inferred_at, registered)
    inferred, residual = _perturbed_pair(problem)
    reading = _floats(registered)
    return ClosureProblem(
        plate_under=plate,
        inferred_foot=open_foot,
        measured_wrench=reading,
        plate_wrench=reading,
        inferred_wrench=_floats(inferred),
        true_inferred_wrench=_floats(_wrench(open_foot)),
        origin_residual=_floats(residual),
        inferred_position=_point_floats(inferred_at),
        measured_position=_point_floats(measured_at),
    )


def contact_flags(wrench: tuple[float, ...]) -> dict[str, bool]:
    """``F_z >= 0``, centre-of-pressure inside the foot, and the friction cone."""
    force_x, force_y, force_z = wrench[0], wrench[1], wrench[2]
    vertical_ok = force_z >= 0.0
    cop_ok = _cop_inside(wrench[3], wrench[4], force_z)
    friction_ok = vertical_ok and _shear(force_x, force_y) <= float(FRICTION_MU) * force_z
    return {
        "fz_nonnegative": vertical_ok,
        "cop_inside": cop_ok,
        "friction_cone": friction_ok,
    }


def _infer(problem: _PureSolve) -> sp.Matrix:
    mapped_plate = transport(problem.plate_at, FRAME_3D)
    mapped_open = transport(problem.open_at, FRAME_3D)
    balance = mapped_plate * _wrench(problem.plate) + mapped_open * _wrench(problem.open_foot)
    return mapped_open.solve(balance + problem.delta - mapped_plate * problem.measured)


def _perturbed_pair(problem: _Perturbed) -> tuple[sp.Matrix, sp.Matrix]:
    true_plate = transport(foot_point(problem.plate), FRAME_3D) * _wrench(problem.plate)
    true_open = transport(foot_point(problem.open_foot), FRAME_3D) * _wrench(problem.open_foot)
    balance = true_plate + true_open + _residual_column(INERTIA_RESIDUAL)
    mapped_plate = transport(problem.measured_at, FRAME_3D)
    mapped_open = transport(problem.inferred_at, FRAME_3D)
    true_open_wrench = _wrench(problem.open_foot)
    residual = balance - mapped_plate * problem.registered - mapped_open * true_open_wrench
    inferred = mapped_open.solve(balance - mapped_plate * problem.registered)
    return inferred, residual


def _other(foot: str) -> str:
    if foot == FOOT_LEAD:
        return FOOT_TRAIL
    return FOOT_LEAD


def _wrench(foot: str) -> sp.Matrix:
    entries = LEAD_WRENCH if foot == FOOT_LEAD else TRAIL_WRENCH
    return sp.Matrix(6, 1, list(entries))


def _residual(name: str) -> sp.Matrix:
    if name not in RESIDUALS:
        raise ValueError(f"residual must be one of {tuple(RESIDUALS)}, got {name!r}")
    return _residual_column(RESIDUALS[name])


def _residual_column(entries: tuple[sp.Expr, ...]) -> sp.Matrix:
    return sp.Matrix(6, 1, list(entries))


def _register(wrench: sp.Matrix) -> sp.Matrix:
    """Rotate force and moment by the same plate-to-lab yaw."""
    cosine, sine = REGISTRATION_COS, REGISTRATION_SIN
    rotation = sp.Matrix([[cosine, -sine, 0], [sine, cosine, 0], [0, 0, 1]])
    return sp.Matrix.vstack(rotation * wrench[:3, :], rotation * wrench[3:, :])


def _shifted(point: Point) -> Point:
    return (
        point[0] + MOCAP_SHIFT[0],
        point[1] + MOCAP_SHIFT[1],
        point[2] + MOCAP_SHIFT[2],
    )


def _cop_inside(moment_x: float, moment_y: float, force_z: float) -> bool:
    if force_z == 0.0:
        return False
    cop_x = -moment_y / force_z
    cop_y = moment_x / force_z
    return abs(cop_x) <= float(HALF_LENGTH_M) and abs(cop_y) <= float(HALF_WIDTH_M)


def _shear(force_x: float, force_y: float) -> float:
    return math.hypot(force_x, force_y)


def _floats(column: sp.Matrix) -> tuple[float, ...]:
    return tuple(float(column[index]) for index in range(column.rows))


def _point_floats(point: Point) -> tuple[float, float, float]:
    return (float(point[0]), float(point[1]), float(point[2]))
