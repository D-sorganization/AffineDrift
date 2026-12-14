"""Exact articulated lower-loop and full-model decoupling oracles (Epic #5968).

The article's articulated-leg entries were backed by a generic-rank numerical
check only; these tests pin the exact rational re-derivation in
``scripts/grf_observability/lower_loop.py``: the @eq-grf_loop_dimension count
per joint, the gauge a frozen or singular leg leaves, and the @sec-decoupling
direct sum on the full model. The oracle recomputes ranks with NumPy floats
and cross-links the frozen-leg row to counts.py; it does not trust the
module's own arithmetic. Panel ``th_a48f2b9c13c0``.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pytest
import sympy as sp

from scripts.grf_observability import newton_euler_matrix
from scripts.grf_observability.lower_loop import (
    arm_closure_map,
    full_model_report,
    leg_joint_map,
    lower_loop_account,
    require_joints,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
ARTICLE = REPO_ROOT / "articles" / "grf-observability-and-loop-decoupling.qmd"
BLOB = "https://github.com/D-sorganization/AffineDrift/blob/main/scripts/grf_observability/"

PUBLISHED_JOINTS = tuple(range(7))
# dim N_lower by joints per leg: min(6, 2k) in space and min(3, 2k) in the plane.
_TORQUE_BY_JOINTS = {
    "3d": (0, 2, 4, 6, 6, 6, 6),
    "planar": (0, 2, 3, 3, 3, 3, 3),
}


def _numpy_rank(matrix: sp.Matrix) -> int:
    if 0 in matrix.shape:
        return 0
    return int(np.linalg.matrix_rank(np.array(matrix.tolist(), dtype=float)))


@pytest.mark.parametrize("frame", ("3d", "planar"))
@pytest.mark.parametrize("joints", PUBLISHED_JOINTS)
def test_torque_family_follows_the_loop_dimension_formula(frame: str, joints: int) -> None:
    row = lower_loop_account(frame, joints)
    assert row.torque_nullity == _TORQUE_BY_JOINTS[frame][joints]
    assert row.rank_base == (6 if frame == "3d" else 3)
    assert row.closure_rows == 2 * row.rank_base
    assert row.torque_nullity == row.rank_closure - row.rank_base
    assert row.torque_nullity + row.gauge_nullity == row.closure_rows - row.rank_base
    assert row.torque_nullity <= row.rank_base


@pytest.mark.parametrize("frame", ("3d", "planar"))
def test_frozen_legs_leave_the_whole_differential_family_as_gauge(frame: str) -> None:
    row = lower_loop_account(frame, 0)
    assert row.torque_nullity == 0
    assert row.gauge_nullity == len(newton_euler_matrix(frame).nullspace())


def test_singular_axes_keep_a_reaction_gauge_at_six_joints() -> None:
    row = lower_loop_account("3d", 6, singular_axes=True)
    assert row.torque_nullity < 6
    assert row.gauge_nullity > 0


def test_ranks_survive_an_independent_numpy_rebuild() -> None:
    for frame in ("3d", "planar"):
        for joints in PUBLISHED_JOINTS:
            lead, trail = leg_joint_map(frame, joints)
            row = lower_loop_account(frame, joints)
            assert _numpy_rank(lead) == min(joints, row.rank_base)
            assert _numpy_rank(trail) == min(joints, row.rank_base)
            assert row.closure_matrix.rows == 2 * row.rank_base
            assert _numpy_rank(row.closure_matrix) == row.rank_closure


def test_unknown_frames_and_out_of_range_joint_counts_fail_closed() -> None:
    with pytest.raises(ValueError, match="frame"):
        lower_loop_account("spacetime", 3)
    with pytest.raises(ValueError, match="joints"):
        require_joints(-1)
    with pytest.raises(ValueError, match="joints"):
        require_joints(9)
    with pytest.raises(ValueError, match="joints"):
        lower_loop_account("3d", 9)


# --- full-model decoupling ---


@pytest.mark.parametrize(
    ("frame", "lower", "upper"),
    (("3d", 6, 6), ("planar", 3, 3)),
)
def test_full_model_torques_split_as_a_direct_sum(frame: str, lower: int, upper: int) -> None:
    report = full_model_report(frame)
    assert report.lower_nullity == lower
    assert report.upper_nullity == upper
    assert report.direct_sum
    assert report.combined_nullity == lower + upper


@pytest.mark.parametrize("frame", ("3d", "planar"))
def test_trunk_torques_are_the_same_in_every_solution(frame: str) -> None:
    report = full_model_report(frame)
    assert report.trunk_rows_zero
    for vector in report.kernel_basis:
        _leg, trunk, _arm = report.split_torques(vector)
        assert trunk == sp.zeros(len(trunk), 1)


@pytest.mark.parametrize("trunk_joints", (0, 1, 3))
def test_the_number_of_trunk_coordinates_does_not_move_the_split(trunk_joints: int) -> None:
    report = full_model_report("3d", trunk_joints=trunk_joints)
    assert report.combined_nullity == 12
    assert report.direct_sum


def test_frozen_legs_hide_the_differential_family_from_the_torque_split() -> None:
    report = full_model_report("3d", joints_per_leg=0)
    assert report.lower_nullity == 0
    assert report.combined_nullity == report.upper_nullity == 6


@pytest.mark.parametrize("frame", ("3d", "planar"))
def test_the_multiplier_gauge_matches_the_lower_loop_account(frame: str) -> None:
    for joints in (0, 2, 6):
        report = full_model_report(frame, joints_per_leg=joints)
        assert report.multiplier_gauge == lower_loop_account(frame, joints).gauge_nullity


@pytest.mark.parametrize("frame", ("3d", "planar"))
def test_ground_reactions_are_blind_to_the_upper_family(frame: str) -> None:
    report = full_model_report(frame)
    assert report.upper_reactions_zero
    assert report.direct_sum


def test_arm_closure_map_has_full_rank_from_three_joints_per_arm() -> None:
    for frame, dim in (("3d", 6), ("planar", 3)):
        assert int(arm_closure_map(frame, 3).rank()) == dim
        assert int(arm_closure_map(frame, 1).rank()) < dim


def test_leg_and_arm_torque_projections_meet_only_at_zero() -> None:
    report = full_model_report("3d")
    leg_parts = [report.split_torques(v)[0] for v in report.kernel_basis]
    arm_parts = [report.split_torques(v)[2] for v in report.kernel_basis]
    assert report.combined_nullity == int(sp.Matrix.hstack(*leg_parts).rank()) + int(
        sp.Matrix.hstack(*arm_parts).rank()
    )


def test_article_links_the_module_and_keeps_the_ledger_honest() -> None:
    article = ARTICLE.read_text(encoding="utf-8")
    assert f"{BLOB}lower_loop.py" in article
    assert "generic-rank" in article
    assert "golden test" in article
    source = (REPO_ROOT / "scripts" / "grf_observability" / "lower_loop.py").read_text(
        encoding="utf-8"
    )
    cited = set(re.findall(r"@((?:sec|eq|tbl)-[\w-]+)", source))
    defined = set(re.findall(r"\{#((?:sec|eq|tbl)-[\w-]+)\}", article))
    assert cited, "lower_loop.py must cite the article anchors it implements"
    assert cited <= defined, sorted(cited - defined)
