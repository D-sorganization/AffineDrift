"""Exact nullspace counts for the four ground-reaction plate layouts.

Whole-body Newton-Euler fixes the net wrench. The remaining unknown is the
differential wrench: 6 in 3D (6+6 unknowns) and 3 in the plane (3+3).
A single plate under both feet is only a frame change of that net wrench, so
it removes none of the differential. A plate under one foot, or a plate under
each foot, removes all of it. Only the dual plate leaves redundant checks.

Article: @sec-counts and @eq-grf_channel_accounting in
``articles/grf-observability-and-loop-decoupling.qmd``.
"""

from __future__ import annotations

import sympy as sp

from scripts.grf_observability.constants import (
    CONFIG_DUAL,
    CONFIG_NO_GRF,
    CONFIG_SINGLE,
    CONFIGURATIONS,
    FOOT_LEAD,
    FRAME_PLANAR,
    FRAMES,
    LEAD_POSITION,
    NEWTON_EULER_ORIGIN,
    PLATE_ORIGIN,
    TRAIL_POSITION,
    TWO_FEET,
    WRENCH_DIM,
)
from scripts.grf_observability.frames import (
    lever_arm,
    require_configuration,
    require_foot,
    require_frame,
    transport,
)
from scripts.grf_observability.models import PlateCount


def newton_euler_matrix(frame: str) -> sp.Matrix:
    """Whole-body balance map from the two foot wrenches to the net wrench."""
    return _balance(require_frame(frame), NEWTON_EULER_ORIGIN)


def observation_matrix(frame: str, configuration: str, plate_under: str = FOOT_LEAD) -> sp.Matrix:
    """Linear map from the two foot wrenches to the plate channels.

    ``plate_under`` is read only for ``one_foot_plate``.
    """
    checked = require_frame(frame)
    selected = require_configuration(configuration)
    dim = WRENCH_DIM[checked]
    if selected == CONFIG_NO_GRF:
        return sp.zeros(0, TWO_FEET * dim)
    if selected == CONFIG_SINGLE:
        return _balance(checked, PLATE_ORIGIN)
    if selected == CONFIG_DUAL:
        return sp.eye(TWO_FEET * dim)
    return _one_foot(dim, require_foot(plate_under))


def single_plate_left_equivalent(frame: str) -> bool:
    """True when the single-plate map is an invertible frame change of balance."""
    checked = require_frame(frame)
    newton = newton_euler_matrix(checked)
    observed = observation_matrix(checked, CONFIG_SINGLE)
    return observed == _origin_shift(checked) * newton


def nullspace_table() -> tuple[PlateCount, ...]:
    """Golden rows: 3D then planar, in configuration order."""
    rows = [_count(frame, configuration) for frame in FRAMES for configuration in CONFIGURATIONS]
    return tuple(rows)


def _balance(frame: str, origin: tuple[sp.Expr, sp.Expr, sp.Expr]) -> sp.Matrix:
    lead = transport(lever_arm(LEAD_POSITION, origin), frame)
    trail = transport(lever_arm(TRAIL_POSITION, origin), frame)
    return sp.Matrix.hstack(lead, trail)


def _one_foot(dim: int, plate_under: str) -> sp.Matrix:
    lead = sp.eye(dim) if plate_under == FOOT_LEAD else sp.zeros(dim)
    trail = sp.eye(dim) if plate_under != FOOT_LEAD else sp.zeros(dim)
    return sp.Matrix.hstack(lead, trail)


def _origin_shift(frame: str) -> sp.Matrix:
    dx_m = PLATE_ORIGIN[0] - NEWTON_EULER_ORIGIN[0]
    dy_m = PLATE_ORIGIN[1] - NEWTON_EULER_ORIGIN[1]
    dz_m = PLATE_ORIGIN[2] - NEWTON_EULER_ORIGIN[2]
    if frame == FRAME_PLANAR:
        return sp.Matrix([[1, 0, 0], [0, 1, 0], [-dz_m, dx_m, 1]])
    shift = sp.eye(6)
    shift[3, 1] = dz_m
    shift[3, 2] = -dy_m
    shift[4, 0] = -dz_m
    shift[4, 2] = dx_m
    shift[5, 0] = dy_m
    shift[5, 1] = -dx_m
    return shift


def _count(frame: str, configuration: str) -> PlateCount:
    newton = newton_euler_matrix(frame)
    observed = observation_matrix(frame, configuration)
    ne_rank, obs_rank, reduction = _ranks(newton, observed)
    unknowns = int(newton.cols)
    row = PlateCount(
        frame=frame,
        configuration=configuration,
        unknowns=unknowns,
        ne_rank=ne_rank,
        observation_rank=obs_rank,
        reduction=reduction,
        nullity=unknowns - ne_rank - reduction,
        redundant_checks=obs_rank - reduction,
        measured_channels=int(observed.rows),
    )
    return _require_consistent(row)


def _ranks(newton: sp.Matrix, observed: sp.Matrix) -> tuple[int, int, int]:
    ne_rank = int(newton.rank())
    if observed.rows == 0:
        return ne_rank, 0, 0
    basis = newton.nullspace()
    null = sp.Matrix.hstack(*basis) if basis else sp.zeros(newton.cols, 0)
    return ne_rank, int(observed.rank()), int((observed * null).rank())


def _require_consistent(row: PlateCount) -> PlateCount:
    """Postcondition: the three rank identities that define the table."""
    expected_nullity = row.unknowns - row.ne_rank - row.reduction
    expected_checks = row.observation_rank - row.reduction
    if row.nullity != expected_nullity or row.redundant_checks != expected_checks:
        raise ValueError(f"rank identity failed for {row.frame} {row.configuration}")
    if row.nullity < 0 or row.reduction < 0 or row.redundant_checks < 0:
        raise ValueError(f"negative rank account for {row.frame} {row.configuration}")
    return row
