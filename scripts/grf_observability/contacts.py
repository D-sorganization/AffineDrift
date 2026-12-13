"""Foot contact-wrench models and the lower-loop rank they leave unknown.

A foot that transmits a full wrench offers 6 (3 planar) independent load
components. Two contact points per foot offer 5 in space: pure forces span
every wrench except a moment about the line joining the points. One contact
point offers only the 3 (2) force components. The lower loop is the null
space of the stacked contact map, of dimension ``c_1 + c_2 - r_b``, which is
@tbl-grf-foot-models.

Article: @tbl-grf-foot-models and @sec-counts in
``articles/grf-observability-and-loop-decoupling.qmd``.
"""

from __future__ import annotations

import sympy as sp

from scripts.grf_observability.constants import (
    FEET,
    FOOT_LEAD,
    FOOT_TRAIL,
    FRAME_3D,
    FRAME_PLANAR,
    FRAMES,
    HALF_LENGTH_M,
    NEWTON_EULER_ORIGIN,
    WRENCH_DIM,
)
from scripts.grf_observability.frames import foot_point, lever_arm, require_frame, transport
from scripts.grf_observability.models import ContactCount

Point = tuple[sp.Expr, sp.Expr, sp.Expr]

FULL_WRENCH = "full_wrench"
TWO_POINT = "two_point"
ONE_POINT = "one_point"
CONTACT_MODELS = (FULL_WRENCH, TWO_POINT, ONE_POINT)
FORCE_DIMENSION = {FRAME_3D: 3, FRAME_PLANAR: 2}
_POINT_OFFSETS = ((HALF_LENGTH_M, 0, 0), (-HALF_LENGTH_M, 0, 0))


def require_model(model: str) -> str:
    """Reject an unknown contact model before any matrix is built."""
    if model not in CONTACT_MODELS:
        raise ValueError(f"contact model must be one of {CONTACT_MODELS}, got {model!r}")
    return model


def contact_basis(frame: str, model: str) -> sp.Matrix:
    """Columns spanning the wrench space one foot's contact can transmit.

    The basis is expressed about the foot centre. Preconditions: ``frame`` is
    ``3d`` or ``planar`` and ``model`` is one of ``CONTACT_MODELS``.
    """
    checked = require_frame(frame)
    require_model(model)
    identity = sp.eye(WRENCH_DIM[checked])
    if model == FULL_WRENCH:
        return identity
    if model == ONE_POINT:
        return identity[:, : FORCE_DIMENSION[checked]]
    return _two_point_basis(checked)


def stacked_contact_map(frame: str, model: str, origin: Point = NEWTON_EULER_ORIGIN) -> sp.Matrix:
    """Stack both feet's contact wrenches, transported to ``origin``.

    Precondition: the feet occupy distinct, non-collinear positions, so the
    rank is the generic one of @tbl-grf-foot-models.
    """
    checked = require_frame(frame)
    basis = contact_basis(checked, model)
    blocks = [transport(lever_arm(foot_point(foot), origin), checked) * basis for foot in FEET]
    return sp.Matrix.hstack(*blocks)


def contact_account(frame: str, model: str) -> ContactCount:
    """Rank account for one contact model: ``c_1 + c_2 - r_b`` lower-loop unknowns."""
    stacked = stacked_contact_map(frame, model)
    components = int(contact_basis(frame, model).rank())
    rank = int(stacked.rank())
    row = ContactCount(
        frame=require_frame(frame),
        model=require_model(model),
        lead_components=components,
        trail_components=components,
        balance_rank=rank,
        nullity=2 * components - rank,
    )
    return _require_consistent(row)


def contact_table() -> tuple[ContactCount, ...]:
    """Golden rows in frame order, then model order."""
    return tuple(contact_account(frame, model) for frame in FRAMES for model in CONTACT_MODELS)


def squeeze_is_along_line(frame: str) -> bool:
    """True when the one-point null vector is the equal-opposite line squeeze."""
    checked = require_frame(frame)
    basis = stacked_contact_map(checked, ONE_POINT).nullspace()
    if len(basis) != 1:
        return False
    return _parallel(basis[0], _line_squeeze(checked))


def _two_point_basis(frame: str) -> sp.Matrix:
    columns = [transport(offset, frame)[:, : FORCE_DIMENSION[frame]] for offset in _POINT_OFFSETS]
    return sp.Matrix.hstack(*columns)


def _line_squeeze(frame: str) -> sp.Matrix:
    delta = lever_arm(foot_point(FOOT_LEAD), foot_point(FOOT_TRAIL))
    if frame == FRAME_PLANAR:
        force = sp.Matrix([delta[0], delta[2]])
    else:
        force = sp.Matrix([delta[0], delta[1], delta[2]])
    return sp.Matrix.vstack(force, -force)


def _parallel(left: sp.Matrix, right: sp.Matrix) -> bool:
    return int(sp.Matrix.hstack(left, right).rank()) <= 1


def _require_consistent(row: ContactCount) -> ContactCount:
    """Postconditions: the rank identity and both dimensions fit the wrench space."""
    if row.nullity != row.lead_components + row.trail_components - row.balance_rank:
        raise ValueError(f"rank identity failed for {row.frame} {row.model}")
    if not 0 <= row.balance_rank <= WRENCH_DIM[row.frame]:
        raise ValueError(f"balance rank outside the wrench space for {row.frame} {row.model}")
    if not 0 <= row.nullity <= WRENCH_DIM[row.frame]:
        raise ValueError(f"nullity outside the wrench space for {row.frame} {row.model}")
    return row
