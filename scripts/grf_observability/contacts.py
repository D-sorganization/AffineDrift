"""Foot contact-wrench models and the lower-loop rank they leave unknown.

A foot that transmits a full wrench offers 6 (3 planar) independent load
components. Two contact points per foot offer 5 in space: pure forces span
every wrench except a moment about the line joining the points. One contact
point offers only the 3 (2) force components. A lifted foot offers none.
The lower loop is the null space of the stacked contact map, of dimension
``c_1 + c_2 - r_b``, which is @tbl-grf-foot-models when both feet share a
model and @tbl-grf-heel-lift when only the trail foot changes.

Article: @tbl-grf-foot-models, @tbl-grf-heel-lift and @sec-counts in
``articles/grf-observability-and-loop-decoupling.qmd``.
"""

from __future__ import annotations

from collections.abc import Callable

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
LIFTED = "lifted"
CONTACT_MODELS = (FULL_WRENCH, TWO_POINT, ONE_POINT)
FOOT_MODELS = (*CONTACT_MODELS, LIFTED)
# Trail foot through the downswing while the lead foot keeps a full wrench.
HEEL_LIFT_PROGRESSION = (FULL_WRENCH, TWO_POINT, ONE_POINT, LIFTED)
FORCE_DIMENSION = {FRAME_3D: 3, FRAME_PLANAR: 2}
_POINT_OFFSETS = ((HALF_LENGTH_M, 0, 0), (-HALF_LENGTH_M, 0, 0))


def require_model(model: str) -> str:
    """Reject an unknown per-foot contact model before any matrix is built.

    Accepts ``CONTACT_MODELS`` and ``LIFTED``; anything that is not one of
    those strings (including ``bool`` and ``None``) is refused.
    """
    if not isinstance(model, str) or model not in FOOT_MODELS:
        raise ValueError(f"contact model must be one of {FOOT_MODELS}, got {model!r}")
    return model


def contact_basis(frame: str, model: str) -> sp.Matrix:
    """Columns spanning the wrench space one foot's contact can transmit.

    The basis is expressed about the foot centre. Preconditions: ``frame`` is
    ``3d`` or ``planar`` and ``model`` is one of ``FOOT_MODELS``. A lifted foot
    has a basis with no columns.
    """
    checked = require_frame(frame)
    require_model(model)
    identity = sp.eye(WRENCH_DIM[checked])
    if model == FULL_WRENCH:
        return identity
    if model == ONE_POINT:
        return identity[:, : FORCE_DIMENSION[checked]]
    if model == LIFTED:
        return sp.zeros(WRENCH_DIM[checked], 0)
    return _two_point_basis(checked)


def stacked_contact_map(
    frame: str,
    model: str,
    origin: Point = NEWTON_EULER_ORIGIN,
    trail_model: str | None = None,
) -> sp.Matrix:
    """Stack both feet's contact wrenches, transported to ``origin``.

    ``model`` is the lead foot's contact model; ``trail_model`` defaults to it.
    Precondition: the feet occupy distinct, non-collinear positions, so the
    rank is the generic one of @tbl-grf-foot-models.
    """
    return _stack(require_frame(frame), _foot_models(model, trail_model), origin, contact_basis)


def independent_basis(frame: str, model: str) -> sp.Matrix:
    """Linearly independent columns of ``contact_basis``: one per load component.

    Two contact points carry six force parameters in space but only five
    independent wrench components, so the raw basis has one redundant column.
    """
    basis = contact_basis(frame, model)
    return sp.Matrix.hstack(sp.zeros(basis.rows, 0), *basis.columnspace())


def independent_contact_map(
    frame: str,
    model: str,
    origin: Point = NEWTON_EULER_ORIGIN,
    trail_model: str | None = None,
) -> sp.Matrix:
    """``stacked_contact_map`` with ``c_1 + c_2`` columns, so its nullity is the count.

    Postcondition: columns minus rank equals ``contact_account(...).nullity``.
    """
    return _stack(require_frame(frame), _foot_models(model, trail_model), origin, independent_basis)


def contact_account(frame: str, model: str, trail_model: str | None = None) -> ContactCount:
    """Rank account for one contact model per foot: ``c_1 + c_2 - r_b`` unknowns.

    ``model`` is the lead foot's model; ``trail_model`` defaults to ``model``,
    which gives the symmetric rows of @tbl-grf-foot-models.
    """
    checked = require_frame(frame)
    lead, trail = _foot_models(model, trail_model)
    lead_components = int(contact_basis(checked, lead).rank())
    trail_components = int(contact_basis(checked, trail).rank())
    rank = int(stacked_contact_map(checked, lead, trail_model=trail).rank())
    row = ContactCount(
        frame=checked,
        model=lead,
        lead_components=lead_components,
        trail_components=trail_components,
        balance_rank=rank,
        nullity=lead_components + trail_components - rank,
        trail_model=trail,
    )
    return _require_consistent(row)


def contact_table() -> tuple[ContactCount, ...]:
    """Golden rows in frame order, then model order."""
    return tuple(contact_account(frame, model) for frame in FRAMES for model in CONTACT_MODELS)


def heel_lift_sequence(frame: str) -> tuple[ContactCount, ...]:
    """Lead foot full wrench; trail foot full, two-point, one-point, lifted.

    This is @tbl-grf-heel-lift. Only the trail foot changes, so the symmetric
    rows of @tbl-grf-foot-models do not apply after the first phase.
    """
    checked = require_frame(frame)
    return tuple(contact_account(checked, FULL_WRENCH, trail) for trail in HEEL_LIFT_PROGRESSION)


def squeeze_is_along_line(frame: str) -> bool:
    """True when the one-point null vector is the equal-opposite line squeeze."""
    checked = require_frame(frame)
    basis = stacked_contact_map(checked, ONE_POINT).nullspace()
    if len(basis) != 1:
        return False
    return _parallel(basis[0], _line_squeeze(checked))


def _foot_models(model: str, trail_model: str | None) -> tuple[str, str]:
    """Lead and trail models; at least one foot must transmit a load."""
    lead = require_model(model)
    trail = lead if trail_model is None else require_model(trail_model)
    if lead == LIFTED and trail == LIFTED:
        raise ValueError("at least one foot must be in contact; both feet are lifted")
    return lead, trail


def _stack(
    frame: str,
    models: tuple[str, str],
    origin: Point,
    basis: Callable[[str, str], sp.Matrix],
) -> sp.Matrix:
    blocks = [
        transport(lever_arm(foot_point(foot), origin), frame) * basis(frame, kind)
        for foot, kind in zip(FEET, models, strict=True)
    ]
    return sp.Matrix.hstack(*blocks)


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
