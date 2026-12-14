"""Exact articulated lower-loop counts and the full-model direct sum.

``counts.py`` and ``contacts.py`` freeze the legs, leaving their differential
family a pure multiplier gauge. This module adds rational revolute chains, so
@eq-grf_loop_dimension ``dim N_lower = rank J_L - rank J_Lb`` is exact joint by
joint: the generic family is ``min(d, 2k)``, a frozen leg keeps the whole
family as gauge, and parallel axes keep a gauge even at six joints. The full
base-leg-trunk-arm system then shows the @sec-decoupling direct sum with zero
trunk-torque movement and an upper family carrying no ground reaction.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import sympy as sp

from scripts.grf_observability.constants import FRAME_PLANAR, NEWTON_EULER_ORIGIN, WRENCH_DIM
from scripts.grf_observability.frames import foot_point, lever_arm, require_frame, transport

MAX_JOINTS = 8
FEET = ("lead", "trail")

# Revolute joints as (wx, wy, wz, px, py, pz): unit axis direction and a point
# on the line. Both feet use the published centres of counts.py; the legs use
# different leading directions so their six lines at k = 3 span the whole
# twist space (translated copies would not).
_LEAD_AXES = (
    (1, 0, 0, 0, 0, 1),
    (0, 1, 0, 1, 0, 0),
    (0, 0, 1, 0, 1, 0),
    (1, 1, 0, 0, 0, 1),
    (0, 1, 1, 1, 1, 0),
    (1, 0, -1, 0, 1, 1),
)
_TRAIL_AXES = (
    (0, 1, 0, 0, 0, 0),
    (0, 0, 1, 0, 0, 0),
    (1, 0, 0, 0, 0, 0),
    (1, 1, 0, 1, 0, 1),
    (0, 1, -1, 0, 1, 1),
    (1, -1, 0, 1, 1, 0),
)
# Every axis parallel: a leg singularity that keeps a reaction gauge even
# with the full six joints, the article's "away from leg singularities".
_SINGULAR_LEAD = tuple((0, 1, 0, j, 0, j * j) for j in range(6))
_SINGULAR_TRAIL = tuple((0, 1, 0, j + 1, 0, j * j - 3) for j in range(6))
# Planar revolute columns (velocity_x, velocity_z, spin) at distinct anchors.
_LEAD_PLANAR = ((-1, -1, 1), (0, 1, 1), (0, 0, 1), (1, 2, 1), (2, -1, 1), (3, 1, 1))
_TRAIL_PLANAR = ((0, 0, 1), (1, 1, 1), (-2, 1, 1), (1, -3, 1), (2, 2, 1), (-1, 4, 1))
# Upper loop: trail-hand and club-point joints at offsets from their own
# anchor, so the closure rows carry arm columns only (@eq-grf_block_support).
_HAND_AXES = ((1, 0, 0, 0, 1, 0), (0, 1, 0, 0, 0, 1), (0, 0, 1, 1, 0, 0))
_CLUB_AXES = ((1, 0, 0, 0, 0, 1), (0, 1, 0, 1, 0, 0), (0, 0, 1, 0, 1, 0))
_HAND_PLANAR = ((0, 1, 1), (1, 0, 1), (1, 1, 1))
_CLUB_PLANAR = ((1, 0, 1), (-1, 1, 1), (2, 0, 1))


@dataclass(frozen=True)
class LowerLoopCount:
    """Rank account of the articulated lower loop for one frame and joint count."""

    frame: str
    joints_per_leg: int
    closure_rows: int
    rank_base: int
    rank_closure: int
    torque_nullity: int
    gauge_nullity: int
    closure_matrix: sp.Matrix = field(repr=False)


@dataclass(frozen=True)
class FullModelReport:
    """Direct-sum account of the undetermined torques of both loops.

    Kernel vectors run ``(tau_L, tau_T, tau_U, lambda_L, lambda_U)``.
    """

    frame: str
    joints_per_leg: int
    trunk_joints: int
    arm_joints: int
    lower_nullity: int
    upper_nullity: int
    combined_nullity: int
    multiplier_gauge: int
    direct_sum: bool
    trunk_rows_zero: bool
    upper_reactions_zero: bool
    kernel_basis: tuple[sp.Matrix, ...] = field(repr=False)

    def split_torques(self, vector: sp.Matrix) -> tuple[sp.Matrix, sp.Matrix, sp.Matrix]:
        """Cut a kernel vector (leg, trunk, arm); precondition: it is in the basis."""
        leg = 2 * self.joints_per_leg
        trunk = leg + self.trunk_joints
        arm = trunk + 2 * self.arm_joints
        return vector[0:leg, 0:1], vector[leg:trunk, 0:1], vector[trunk:arm, 0:1]


def require_joints(joints_per_leg: int) -> int:
    """Reject joint counts outside the articulated range before any matrix."""
    return _require_count(joints_per_leg, "joints per leg", 0, MAX_JOINTS)


def leg_joint_map(
    frame: str, joints_per_leg: int, *, singular_axes: bool = False
) -> tuple[sp.Matrix, sp.Matrix]:
    """Both legs' joint twist columns, each expressed at its own foot centre."""
    checked = require_frame(frame)
    joints = require_joints(joints_per_leg)
    if checked == FRAME_PLANAR:
        blocks = (_columns(_LEAD_PLANAR[:joints]), _columns(_TRAIL_PLANAR[:joints]))
    else:
        lead_axes = _SINGULAR_LEAD if singular_axes else _LEAD_AXES
        trail_axes = _SINGULAR_TRAIL if singular_axes else _TRAIL_AXES
        blocks = (
            _screw_columns(lead_axes[:joints], sp.Matrix(foot_point("lead"))),
            _screw_columns(trail_axes[:joints], sp.Matrix(foot_point("trail"))),
        )
    if blocks[0].rank() != blocks[1].rank():
        raise ValueError(f"asymmetric leg rank for {checked} at {joints} joints per leg")
    return blocks


def closure_jacobian(frame: str, joints_per_leg: int, *, singular_axes: bool = False) -> sp.Matrix:
    """Foot-velocity Jacobian ``J_L`` of both welded feet over ``(v_b, q_L)``."""
    checked = require_frame(frame)
    joints = require_joints(joints_per_leg)
    dim = WRENCH_DIM[checked]
    lead, trail = leg_joint_map(checked, joints, singular_axes=singular_axes)
    rows = [
        sp.Matrix.hstack(
            _twist_map(checked, foot),
            block if foot == "lead" else sp.zeros(dim, joints),
            block if foot == "trail" else sp.zeros(dim, joints),
        )
        for foot, block in zip(FEET, (lead, trail), strict=True)
    ]
    return sp.Matrix.vstack(*rows)


def lower_loop_account(
    frame: str, joints_per_leg: int, *, singular_axes: bool = False
) -> LowerLoopCount:
    """Exact @eq-grf_loop_dimension account for one articulated configuration."""
    checked = require_frame(frame)
    joints = require_joints(joints_per_leg)
    jacobian = closure_jacobian(checked, joints, singular_axes=singular_axes)
    base_map = sp.Matrix.hstack(*[_twist_map(checked, foot) for foot in FEET])
    rank_base, rank_closure = int(base_map.rank()), int(jacobian.rank())
    row = LowerLoopCount(
        frame=checked,
        joints_per_leg=joints,
        closure_rows=int(jacobian.rows),
        rank_base=rank_base,
        rank_closure=rank_closure,
        torque_nullity=rank_closure - rank_base,
        gauge_nullity=int(jacobian.rows) - rank_closure,
        closure_matrix=jacobian,
    )
    return _require_consistent(row)


def arm_closure_map(frame: str, arm_joints: int) -> sp.Matrix:
    """Trail-hand-minus-club closure rows over both arms' joints (@eq-grf_block_support)."""
    checked = require_frame(frame)
    joints = _require_count(arm_joints, "arm joints", 1, 3)
    zero = sp.zeros(3, 1)
    if checked == FRAME_PLANAR:
        hand, club = _columns(_HAND_PLANAR[:joints]), _columns(_CLUB_PLANAR[:joints])
    else:
        hand = _screw_columns(_HAND_AXES[:joints], zero)
        club = _screw_columns(_CLUB_AXES[:joints], zero)
    stacked = sp.Matrix.hstack(-club, hand)
    if int(stacked.rank()) != min(WRENCH_DIM[checked], 2 * joints):
        raise ValueError(f"unexpected arm closure rank for {checked} at {joints} joints per arm")
    return stacked


def full_model_report(
    frame: str,
    *,
    joints_per_leg: int = 6,
    trunk_joints: int = 2,
    arm_joints: int = 3,
    singular_axes: bool = False,
) -> FullModelReport:
    """Solve ``[S^T J_L^T J_U^T] x = 0`` exactly and audit the split of x."""
    checked = require_frame(frame)
    joints = require_joints(joints_per_leg)
    trunk = _require_count(trunk_joints, "trunk joints", 0, 4)
    arms = _require_count(arm_joints, "arm joints", 1, 3)
    leg_end, trunk_end = 2 * joints, 2 * joints + trunk
    torque_end = trunk_end + 2 * arms
    system = _system_matrix(checked, joints, trunk, arms, singular_axes=singular_axes)
    basis = system.nullspace()
    lower = _rank_of_parts(basis, slice(0, leg_end))
    upper = _rank_of_parts(basis, slice(trunk_end, torque_end))
    combined = _rank_of_parts(basis, slice(0, torque_end))
    report = FullModelReport(
        frame=checked,
        joints_per_leg=joints,
        trunk_joints=trunk,
        arm_joints=arms,
        lower_nullity=lower,
        upper_nullity=upper,
        combined_nullity=combined,
        multiplier_gauge=len(basis) - combined,
        direct_sum=combined == lower + upper,
        trunk_rows_zero=all(_is_zero(v[leg_end:trunk_end, 0:1]) for v in basis),
        upper_reactions_zero=_upper_reactions_zero(basis, checked, leg_end, torque_end),
        kernel_basis=tuple(basis),
    )
    return _require_consistent_model(report)


def _require_count(value: int, label: str, low: int, high: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f"{label} must be an integer, got {value!r}")
    if not low <= value <= high:
        raise ValueError(f"{label} must be between {low} and {high}, got {value}")
    return value


def _columns(entries: tuple) -> sp.Matrix:
    if not entries:
        return sp.zeros(3, 0)
    return sp.Matrix.hstack(*[sp.Matrix(entry) for entry in entries])


def _screw_columns(table: tuple, anchor: sp.Matrix) -> sp.Matrix:
    """Spatial revolute twist columns ``(omega x (anchor - point), omega)``."""
    if not table:
        return sp.zeros(6, 0)
    columns = []
    for wx, wy, wz, px, py, pz in table:
        w = sp.Matrix([wx, wy, wz])
        columns.append(sp.Matrix.vstack(w.cross(anchor - sp.Matrix([px, py, pz])), w))
    return sp.Matrix.hstack(*columns)


def _twist_map(frame: str, foot: str) -> sp.Matrix:
    """Base twist to foot twist: the transpose of the wrench transport."""
    return transport(lever_arm(foot_point(foot), NEWTON_EULER_ORIGIN), frame).T


def _rank_of_parts(basis: list[sp.Matrix], part: slice) -> int:
    if not basis or part.stop <= part.start:
        return 0
    return int(sp.Matrix.hstack(*[v[part.start : part.stop, 0:1] for v in basis]).rank())


def _system_matrix(
    frame: str, joints: int, trunk: int, arms: int, *, singular_axes: bool
) -> sp.Matrix:
    dim = WRENCH_DIM[frame]
    leg_count, arm_count = 2 * joints, 2 * arms
    lead, trail = leg_joint_map(frame, joints, singular_axes=singular_axes)
    tau_l = sp.Matrix.vstack(
        sp.zeros(dim, leg_count), sp.eye(leg_count), sp.zeros(trunk + arm_count, leg_count)
    )
    tau_t = sp.Matrix.vstack(
        sp.zeros(dim + leg_count, trunk), sp.eye(trunk), sp.zeros(arm_count, trunk)
    )
    tau_u = sp.Matrix.vstack(sp.zeros(dim + leg_count + trunk, arm_count), sp.eye(arm_count))
    reaction_l = sp.Matrix.vstack(
        sp.Matrix.hstack(*[_wrench_base(frame, foot) for foot in FEET]),
        sp.Matrix.hstack(lead.T, sp.zeros(joints, dim)),
        sp.Matrix.hstack(sp.zeros(joints, dim), trail.T),
        sp.zeros(trunk + arm_count, 2 * dim),
    )
    reaction_u = sp.Matrix.vstack(
        sp.zeros(dim + leg_count + trunk, dim), arm_closure_map(frame, arms).T
    )
    return sp.Matrix.hstack(tau_l, tau_t, tau_u, reaction_l, reaction_u)


def _wrench_base(frame: str, foot: str) -> sp.Matrix:
    """Base rows of ``J_L^T``: the foot wrench transported to the origin."""
    return transport(lever_arm(foot_point(foot), NEWTON_EULER_ORIGIN), frame)


def _is_zero(matrix: sp.Matrix) -> bool:
    return all(entry == 0 for column in matrix.tolist() for entry in column)


def _upper_reactions_zero(
    basis: list[sp.Matrix], frame: str, leg_end: int, torque_end: int
) -> bool:
    width = 2 * WRENCH_DIM[frame]
    for vector in basis:
        reactions = vector[torque_end : torque_end + width, 0:1]
        if not _is_zero(reactions) and _is_zero(vector[0:leg_end, 0:1]):
            return False
    return True


def _require_consistent(row: LowerLoopCount) -> LowerLoopCount:
    """Postconditions: the two rank identities and the bound of @eq-grf_loop_dimension."""
    if row.torque_nullity != row.rank_closure - row.rank_base:
        raise ValueError(f"rank identity failed for {row.frame} at {row.joints_per_leg} joints")
    if row.torque_nullity + row.gauge_nullity != row.closure_rows - row.rank_base:
        raise ValueError(f"gauge split failed for {row.frame} at {row.joints_per_leg} joints")
    if not 0 <= row.torque_nullity <= row.rank_base:
        raise ValueError(f"torque family outside the wrench space for {row.frame}")
    return row


def _require_consistent_model(report: FullModelReport) -> FullModelReport:
    """Postconditions: the torque projection cannot exceed the loop families."""
    if report.combined_nullity > report.lower_nullity + report.upper_nullity:
        raise ValueError(f"projection rank exceeds loop sum for {report.frame}")
    if report.multiplier_gauge < 0:
        raise ValueError(f"negative multiplier gauge for {report.frame}")
    return report
