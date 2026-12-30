"""Free-moment gate for a ground wrench (#5968), the fourth one-sided foot check.

``w = [Fx, Fy, Fz, Mx, My, Mz]`` in N and N*m at the ground plane. The expected
bounds below come from explicit patch loads, never from the module under test:
non-negative vertex loads with tractions inside the Coulomb cone are a contact the
gate must accept, and the best such contact must sit exactly on the bound.
"""

from __future__ import annotations

import math
from typing import Any, cast

import numpy as np
import pytest
from numpy.typing import NDArray

from src.affinedrift.grf.cop_bounds import (
    GRFContractError,
    SupportPolygonBoundsError,
    VerticalGRFPositivityError,
)
from src.affinedrift.grf.free_moment import (
    FreeMomentError,
    check_free_moment,
    check_free_moment_trajectory,
)

MU = 0.6
FOOT = np.array([[-0.13, -0.05], [0.13, -0.05], [0.13, 0.05], [-0.13, 0.05]])
HALF_DIAGONAL = math.hypot(0.13, 0.05)
CENTRED_LIMIT = MU * 700.0 * HALF_DIAGONAL


def _patch_wrench(
    points: NDArray[np.float64], loads: NDArray[np.float64], tractions: NDArray[np.float64]
) -> NDArray[np.float64]:
    """Sum the point forces of one contact patch into a wrench about the origin."""
    forces = np.column_stack([tractions, loads])
    arms = np.column_stack([points, np.zeros(len(points))])
    return np.concatenate([forces.sum(axis=0), np.cross(arms, forces).sum(axis=0)])


def _twist_wrench(loads: NDArray[np.float64], scale: float = 1.0) -> NDArray[np.float64]:
    """Load the foot corners and drag every corner around the centre of pressure."""
    cop = loads @ FOOT / loads.sum()
    arm = FOOT - cop
    radius = np.linalg.norm(arm, axis=1, keepdims=True)
    around = np.column_stack([-arm[:, 1], arm[:, 0]]) / np.where(radius > 0.0, radius, 1.0)
    return _patch_wrench(FOOT, loads, scale * MU * loads[:, None] * around)


def test_offset_force_without_twist_has_no_free_moment() -> None:
    """The raw Mz of a sheared, offset load is lever arm, not free moment."""
    wrench = _patch_wrench(np.array([[0.08, -0.03]]), np.array([700.0]), np.array([[90.0, 120.0]]))
    assert abs(wrench[5]) > 10.0
    result = check_free_moment(wrench, FOOT, MU)
    assert result.free_moment_nm == pytest.approx(0.0, abs=1e-12)
    assert result.utilisation == pytest.approx(0.0, abs=1e-12)


@pytest.mark.parametrize("sign", [1.0, -1.0])
def test_centred_load_reaches_the_half_diagonal_bound_in_both_directions(sign: float) -> None:
    result = check_free_moment(_twist_wrench(np.full(4, 175.0), sign), FOOT, MU, tol_nm=1e-9)
    assert result.effective_radius_m == pytest.approx(HALF_DIAGONAL)
    assert result.limit_nm == pytest.approx(CENTRED_LIMIT)
    assert result.free_moment_nm == pytest.approx(sign * CENTRED_LIMIT)
    assert result.margin_nm == pytest.approx(0.0, abs=1e-9)
    assert result.utilisation == pytest.approx(1.0)


@pytest.mark.parametrize("sign", [1.0, -1.0])
def test_more_twist_than_the_patch_can_carry_is_rejected(sign: float) -> None:
    with pytest.raises(FreeMomentError, match="free moment"):
        check_free_moment(_twist_wrench(np.full(4, 175.0), 1.001 * sign), FOOT, MU)


def test_every_friction_feasible_patch_load_is_accepted() -> None:
    rng = np.random.default_rng(5968)
    seen = 0.0
    for _ in range(300):
        loads = rng.dirichlet(np.full(4, 0.4)) * rng.uniform(50.0, 1500.0)
        angle = rng.uniform(0.0, 2.0 * np.pi, 4)
        size = MU * loads * rng.uniform(0.0, 1.0, 4)
        tractions = size[:, None] * np.column_stack([np.cos(angle), np.sin(angle)])
        wrench = _patch_wrench(FOOT, loads, tractions)
        seen = max(seen, check_free_moment(wrench, FOOT, MU, tol_nm=1e-9).utilisation)
        worst = check_free_moment(_twist_wrench(loads), FOOT, MU, tol_nm=1e-9)
        assert worst.margin_nm >= -1e-9
    assert seen > 0.5, "the sample never approaches the bound, so it tests nothing"


def test_bound_shrinks_as_the_centre_of_pressure_nears_a_corner() -> None:
    """A load on one corner cannot twist, although the far corner is a diagonal away."""
    corner = np.array([100.0, 0.0, 700.0, 0.05 * 700.0, -0.13 * 700.0, -5.0])
    result = check_free_moment(corner, FOOT, MU)
    assert result.effective_radius_m == pytest.approx(0.0, abs=1e-6)
    twisted = corner + np.array([0.0, 0.0, 0.0, 0.0, 0.0, 1.0])
    with pytest.raises(FreeMomentError):
        check_free_moment(twisted, FOOT, MU)


def test_bound_depends_on_neither_origin_nor_vertex_order() -> None:
    wrench = _twist_wrench(np.array([300.0, 100.0, 200.0, 50.0]), 0.7)
    base = check_free_moment(wrench, FOOT, MU)
    shift = np.array([0.4, -1.1])
    moved = wrench.copy()
    moved[3:] += np.cross(np.append(shift, 0.0), wrench[:3])
    for polygon, load in ((FOOT + shift, moved), (FOOT[::-1], wrench)):
        other = check_free_moment(load, polygon, MU)
        assert other.free_moment_nm == pytest.approx(base.free_moment_nm)
        assert other.limit_nm == pytest.approx(base.limit_nm)


def test_centre_of_pressure_and_vertical_load_are_checked_first() -> None:
    with pytest.raises(SupportPolygonBoundsError):
        check_free_moment([0.0, 0.0, 700.0, 0.0, -0.5 * 700.0, 0.0], FOOT, MU)
    with pytest.raises(VerticalGRFPositivityError):
        check_free_moment([0.0, 0.0, 0.0, 0.0, 0.0, 0.0], FOOT, MU)


@pytest.mark.parametrize("mu", [0.0, -0.5, math.nan, math.inf, True, "0.6", None, 10.1])
def test_invalid_mu_is_rejected(mu: object) -> None:
    with pytest.raises(GRFContractError, match="mu"):
        check_free_moment(_twist_wrench(np.full(4, 175.0), 0.5), FOOT, cast(Any, mu))


@pytest.mark.parametrize("tol", [-1e-9, math.nan, math.inf, True, "0", 2e-3])
def test_tolerance_is_round_off_slack_and_cannot_switch_the_gate_off(tol: object) -> None:
    with pytest.raises(GRFContractError, match="tol_nm"):
        check_free_moment(_twist_wrench(np.full(4, 175.0), 0.5), FOOT, MU, tol_nm=cast(Any, tol))


@pytest.mark.parametrize("bad", [[0.0] * 5, [0.0, 0.0, math.nan, 0.0, 0.0, 0.0], [True] * 6])
def test_malformed_wrench_is_rejected(bad: object) -> None:
    with pytest.raises(GRFContractError, match="wrench"):
        check_free_moment(cast(Any, bad), FOOT, MU)


def test_trajectory_names_the_first_bad_frame() -> None:
    good, bad = (_twist_wrench(np.full(4, 175.0), s) for s in (0.5, 1.5))
    results = check_free_moment_trajectory(np.array([good, good]), FOOT, MU)
    assert [r.utilisation for r in results] == pytest.approx([0.5, 0.5])
    with pytest.raises(FreeMomentError, match="frame 1"):
        check_free_moment_trajectory(np.array([good, bad, bad]), FOOT, MU)
    with pytest.raises(GRFContractError, match="shape"):
        check_free_moment_trajectory(np.zeros((0, 6)), FOOT, MU)
