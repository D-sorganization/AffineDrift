"""Exact rank account for the two-arm closed loop at the grip.

The club is held by two hands whose contact points are frozen in a club
frame whose shaft axis is +x. Two full hand wrenches leave an internal
family of 6 components in space and 3 in the plane; two point hands leave
one invisible squeeze along the line joining the hands, the grip twin of
the point-foot row of @tbl-grf-foot-models, and in the plane two pinned
hands give four multipliers against three club equations. Loosening the
hand-club joint restricts the closure to the rows it can transmit — weld,
shaft-free twist, ball — and the upper-loop family is the rank of that
restricted arm map, so it falls 6, 5, 3 and drops further at a
rank-deficient arm: the count of @eq-grf_loop_dimension, not the nominal
row count.

Article: "The Same Structure at the Grip" and @sec-decoupling in
``articles/grf-observability-and-loop-decoupling.qmd``.
"""

from __future__ import annotations

import sympy as sp

from scripts.grf_observability.constants import (
    FRAME_3D,
    FRAME_PLANAR,
    FRAMES,
    GRIP_REFERENCE,
    HANDS,
    LEAD_HAND,
    LEAD_HAND_POSITION,
    TRAIL_HAND,
    TRAIL_HAND_POSITION,
    WRENCH_DIM,
)
from scripts.grf_observability.contacts import FORCE_DIMENSION, FULL_WRENCH, ONE_POINT
from scripts.grf_observability.frames import lever_arm, require_frame, transport
from scripts.grf_observability.models import GripCount

Point = tuple[sp.Expr, sp.Expr, sp.Expr]

GRIP_MODELS = (FULL_WRENCH, ONE_POINT)
WELD = "weld"
SHAFT_FREE = "shaft_free"
BALL = "ball"
RESTRICTIONS = (WELD, SHAFT_FREE, BALL)
# Wrench components each hand-club joint can transmit, in the club frame of
# ``constants`` (force_x, force_y, force_z, moment_x, moment_y, moment_z);
# the planar frame keeps (force_x, force_z, moment_y).
_CLOSURE_ROWS: dict[tuple[str, str], tuple[int, ...]] = {
    (FRAME_3D, WELD): (0, 1, 2, 3, 4, 5),
    (FRAME_3D, SHAFT_FREE): (0, 1, 2, 4, 5),
    (FRAME_3D, BALL): (0, 1, 2),
    (FRAME_PLANAR, WELD): (0, 1, 2),
    (FRAME_PLANAR, BALL): (0, 1),
}


def require_grip_model(model: str) -> str:
    """Reject an unknown grip contact model before any matrix is built."""
    if model not in GRIP_MODELS:
        raise ValueError(f"grip model must be one of {GRIP_MODELS}, got {model!r}")
    return model


def require_restriction(restriction: str) -> str:
    """Reject an unknown hand-club joint restriction."""
    if restriction not in RESTRICTIONS:
        raise ValueError(f"closure restriction must be one of {RESTRICTIONS}, got {restriction!r}")
    return restriction


def hand_point(hand: str) -> Point:
    """Return the grip contact coordinates of the ``lead`` or ``trail`` hand."""
    if hand not in HANDS:
        raise ValueError(f"grip hand must be one of {HANDS}, got {hand!r}")
    return LEAD_HAND_POSITION if hand == LEAD_HAND else TRAIL_HAND_POSITION


def hand_basis(frame: str, model: str) -> sp.Matrix:
    """Columns spanning the wrench space one hand contact can transmit.

    The basis is expressed about the hand's own contact point.
    """
    checked = require_frame(frame)
    checked_model = require_grip_model(model)
    identity = sp.eye(WRENCH_DIM[checked])
    if checked_model == FULL_WRENCH:
        return identity
    return identity[:, : FORCE_DIMENSION[checked]]


def stacked_grip_map(frame: str, model: str) -> sp.Matrix:
    """Stack both hands' grip wrenches, transported to the grip reference.

    Precondition: the hands grasp at distinct points, so the rank is the
    generic one quoted in the article's grip section.
    """
    checked = require_frame(frame)
    basis = hand_basis(checked, model)
    blocks = [
        transport(lever_arm(hand_point(hand), GRIP_REFERENCE), checked) * basis for hand in HANDS
    ]
    return sp.Matrix.hstack(*blocks)


def grip_account(frame: str, model: str) -> GripCount:
    """Rank account for one grip model: ``c_1 + c_2 - r_g`` internal unknowns."""
    checked = require_frame(frame)
    stacked = stacked_grip_map(checked, model)
    components = int(hand_basis(checked, model).rank())
    rank = int(stacked.rank())
    row = GripCount(
        frame=checked,
        model=require_grip_model(model),
        lead_components=components,
        trail_components=components,
        net_rank=rank,
        internal_nullity=2 * components - rank,
    )
    return _require_consistent(row)


def grip_table() -> tuple[GripCount, ...]:
    """Golden rows in frame order, then model order."""
    return tuple(grip_account(frame, model) for frame in FRAMES for model in GRIP_MODELS)


def hand_squeeze_is_along_line(frame: str) -> bool:
    """True when the point-hand null vector is the equal-opposite line squeeze."""
    checked = require_frame(frame)
    basis = stacked_grip_map(checked, ONE_POINT).nullspace()
    if len(basis) != 1:
        return False
    return _parallel(basis[0], _hand_line_squeeze(checked))


def closure_rows(frame: str, restriction: str) -> tuple[int, ...]:
    """Wrench components a restricted hand-club joint can still transmit."""
    checked = require_frame(frame)
    checked_restriction = require_restriction(restriction)
    key = (checked, checked_restriction)
    if key not in _CLOSURE_ROWS:
        raise ValueError(f"{checked_restriction} twist release needs the spatial frame")
    return _CLOSURE_ROWS[key]


def closure_family(frame: str, restriction: str, arm_map: sp.Matrix) -> int:
    """Upper-loop unknowns a restricted grip leaves, by @eq-grf_loop_dimension.

    ``arm_map`` maps arm joint rates to the trail-hand twist at the grip
    reference; the closure has no base columns, so the family is the rank of
    the restricted arm map, never the nominal transmittable row count.
    """
    checked = require_frame(frame)
    rows = closure_rows(checked, restriction)
    dim = WRENCH_DIM[checked]
    if arm_map.rows != dim:
        raise ValueError(f"arm map must carry {dim} twist rows, got {arm_map.rows}")
    selector = sp.eye(dim)[list(rows), :]
    return int((selector * arm_map).rank())


def published_closure_families() -> dict[str, int]:
    """The spatial ladder 6 (WELD) to 5 (SHAFT_FREE) to 3 (BALL) at a full arm."""
    full_arm = sp.Matrix.eye(WRENCH_DIM[FRAME_3D])
    return {
        restriction: closure_family(FRAME_3D, restriction, full_arm) for restriction in RESTRICTIONS
    }


def _hand_line_squeeze(frame: str) -> sp.Matrix:
    delta = lever_arm(hand_point(LEAD_HAND), hand_point(TRAIL_HAND))
    if frame == FRAME_PLANAR:
        force = sp.Matrix([delta[0], delta[2]])
    else:
        force = sp.Matrix([delta[0], delta[1], delta[2]])
    return sp.Matrix.vstack(force, -force)


def _parallel(left: sp.Matrix, right: sp.Matrix) -> bool:
    return int(sp.Matrix.hstack(left, right).rank()) <= 1


def _require_consistent(row: GripCount) -> GripCount:
    """Postconditions: the rank identity and both dimensions fit the wrench space."""
    if row.internal_nullity != row.lead_components + row.trail_components - row.net_rank:
        raise ValueError(f"rank identity failed for {row.frame} {row.model}")
    if not 0 <= row.net_rank <= WRENCH_DIM[row.frame]:
        raise ValueError(f"net rank outside the wrench space for {row.frame} {row.model}")
    if row.internal_nullity < 0:
        raise ValueError(f"negative internal family for {row.frame} {row.model}")
    return row
