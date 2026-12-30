"""Degenerate geometry, zero limits and refused inputs of the free-moment gate (#5968).

Regressions for the review of the gate: vertex triples without area, a centre of
pressure on a vertex or just outside an edge, a friction bound of exactly zero, and
outlines large enough to make the triple search expensive.
"""

from __future__ import annotations

import ast
import math
import warnings
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import numpy as np
import pytest
from numpy.typing import NDArray
from scipy.optimize import linprog

from src.affinedrift.grf import cop_bounds, free_moment
from src.affinedrift.grf.cop_bounds import (
    GRFContractError,
    InvalidSupportPolygonError,
    SupportPolygonBoundsError,
    VerticalGRFPositivityError,
)
from src.affinedrift.grf.free_moment import (
    FreeMomentError,
    check_free_moment,
    check_free_moment_trajectory,
)

pytestmark = pytest.mark.unit

MU = 0.6
FZ = 700.0
FOOT = np.array([[-0.13, -0.05], [0.13, -0.05], [0.13, 0.05], [-0.13, 0.05]])
FOOT_WITH_EDGE_VERTEX = np.insert(FOOT, 1, [0.0, -0.05], axis=0)
HALF_DIAGONAL = math.hypot(0.13, 0.05)
CORNER = (0.13, 0.05)


@pytest.fixture(autouse=True)
def _runtime_warnings_are_errors() -> Iterator[None]:
    """Any 0/0 or overflow inside the gate fails the test that provoked it."""
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        yield


def _load_at(cop: tuple[float, float], free_nm: float = 0.0) -> NDArray[np.float64]:
    """Shear-free wrench with its centre of pressure at ``cop`` and a given twist."""
    return np.array([0.0, 0.0, FZ, cop[1] * FZ, -cop[0] * FZ, free_nm])


def _ellipse(count: int) -> NDArray[np.float64]:
    angle = np.linspace(0.0, 2.0 * np.pi, count, endpoint=False)
    return np.column_stack([0.13 * np.cos(angle), 0.05 * np.sin(angle)])


def _radius_by_linear_program(cop: NDArray[np.float64], polygon: NDArray[np.float64]) -> float:
    """Solve the definition of ``rho`` directly, independently of the triple search."""
    arms = np.linalg.norm(polygon - cop, axis=1)
    balance = np.vstack([np.ones(len(polygon)), (polygon - cop).T])
    solution = linprog(-arms, A_eq=balance, b_eq=[1.0, 0.0, 0.0], bounds=(0.0, None))
    return float(-solution.fun)


# --- vertex triples without area ---------------------------------------------------


@pytest.mark.parametrize(
    ("cop", "expected"),
    [((0.0, 0.0), HALF_DIAGONAL), ((0.0, -0.05), 0.13)],
    ids=["centre", "on-the-edge-vertex"],
)
def test_collinear_edge_vertex_leaves_the_radius_exact(
    cop: tuple[float, float], expected: float
) -> None:
    """A vertex inside an edge adds a zero-area triple and no lever arm."""
    radius = free_moment._effective_radius(np.array(cop), FOOT_WITH_EDGE_VERTEX)
    assert radius == pytest.approx(expected, rel=1e-12)


def test_nearly_collinear_vertex_reaches_the_gate_without_a_zero_division() -> None:
    """The polygon validator admits this outline, yet one triple rounds to zero area."""
    outline = np.array([[-64.0, 0.0], [0.0, -1e-16], [64.0, 0.0], [64.0, 32.0], [-64.0, 32.0]])
    result = check_free_moment(_load_at((0.0, 16.0)), outline, MU)
    assert result.effective_radius_m == pytest.approx(math.hypot(64.0, 16.0), rel=1e-12)


def test_round_off_area_of_a_rotated_edge_triple_does_not_inflate_the_radius() -> None:
    """Turned by 5 degrees, the flat triple has a tiny area and meaningless load shares."""
    turn = math.radians(5.0)
    rotation = np.array([[math.cos(turn), -math.sin(turn)], [math.sin(turn), math.cos(turn)]])
    cop = rotation @ np.array([-0.1, -0.05])
    radius = free_moment._effective_radius(cop, FOOT_WITH_EDGE_VERTEX @ rotation.T)
    # On an edge only its two ends carry load: 2 * 0.03 * 0.23 / 0.26.
    assert radius == pytest.approx(2.0 * 0.03 * 0.23 / 0.26, rel=1e-9)


def test_exactly_collinear_vertex_is_refused_by_the_public_gate() -> None:
    with pytest.raises(InvalidSupportPolygonError, match="collinear"):
        check_free_moment(_load_at((0.0, 0.0)), FOOT_WITH_EDGE_VERTEX, MU)


def test_vertices_on_one_line_are_refused() -> None:
    line = np.array([[0.0, 0.0], [1.0, 0.0], [2.0, 0.0], [3.0, 0.0]])
    with pytest.raises(GRFContractError, match="centre of pressure"):
        free_moment._effective_radius(np.array([1.5, 0.0]), line)


# --- load shares stay a pressure distribution --------------------------------------


def test_centre_of_pressure_just_outside_an_edge_does_not_lengthen_the_radius() -> None:
    """Clipped shares must still sum to one, or round-off relaxes the bound."""
    radius = free_moment._effective_radius(np.array([0.0, -0.05 - 1e-9]), FOOT)
    assert radius <= 0.13 * (1.0 + 1e-12)
    assert radius == pytest.approx(0.13, rel=1e-12)


def test_radius_matches_a_linear_program_on_random_outlines() -> None:
    rng = np.random.default_rng(6414)
    for _ in range(60):
        polygon = _ellipse(int(rng.integers(3, 13))) + rng.uniform(-1.0, 1.0, 2)
        cop = rng.dirichlet(np.full(len(polygon), 0.5)) @ polygon
        radius = free_moment._effective_radius(cop, polygon)
        assert radius == pytest.approx(_radius_by_linear_program(cop, polygon), abs=1e-7)


# --- a bound of exactly zero -------------------------------------------------------


@pytest.mark.parametrize("corner", [tuple(row) for row in FOOT])
def test_corner_load_has_exactly_zero_radius_and_limit(corner: tuple[float, float]) -> None:
    result = check_free_moment(_load_at(corner), FOOT, MU)
    assert (result.effective_radius_m, result.limit_nm) == (0.0, 0.0)
    assert (result.free_moment_nm, result.utilisation) == (0.0, 0.0)


def test_corner_radius_is_zero_despite_round_off_in_the_centre_of_pressure() -> None:
    beside = np.array(CORNER) - 1e-15
    assert free_moment._effective_radius(beside, FOOT) == 0.0


@pytest.mark.parametrize("free_nm", [5e-4, -5e-4])
def test_twist_admitted_by_tolerance_on_a_zero_limit_is_not_reported_unused(
    free_nm: float,
) -> None:
    result = check_free_moment(_load_at(CORNER, free_nm), FOOT, MU, tol_nm=1e-3)
    assert result.limit_nm == 0.0
    assert result.margin_nm == pytest.approx(-5e-4)
    assert result.utilisation > 0.0
    assert math.isinf(result.utilisation)


def test_blunt_vertex_is_not_mistaken_for_a_corner() -> None:
    """A vertex 1e-14 m proud of an edge still has both edge ends to twist on."""
    blunt = np.insert(FOOT, 1, [0.0, -0.05 - 1e-14], axis=0)
    result = check_free_moment(_load_at((0.0, -0.05)), blunt, MU)
    assert result.effective_radius_m == pytest.approx(0.13, rel=1e-9)


# --- sign of the shift and the breach ----------------------------------------------


def test_moment_shift_uses_the_documented_signs() -> None:
    """``Mz - px*Fy + py*Fx`` with p = (0.05, -0.02): 5 - 0.05*40 - 0.02*30 = 2.4 N*m."""
    wrench = np.array([30.0, 40.0, FZ, -0.02 * FZ, -0.05 * FZ, 5.0])
    assert check_free_moment(wrench, FOOT, MU).free_moment_nm == pytest.approx(2.4, abs=1e-12)


@pytest.mark.parametrize("sign", [1.0, -1.0])
def test_excess_torque_raises_free_moment_error(sign: float) -> None:
    limit = MU * FZ * HALF_DIAGONAL
    assert check_free_moment(_load_at((0.0, 0.0), sign * 0.999 * limit), FOOT, MU).margin_nm > 0.0
    with pytest.raises(FreeMomentError, match="exceeds the friction bound"):
        check_free_moment(_load_at((0.0, 0.0), sign * 1.001 * limit), FOOT, MU)


# --- outline size ------------------------------------------------------------------


def test_outline_size_is_capped_for_both_entry_points() -> None:
    cap = free_moment.MAX_POLYGON_VERTICES
    wrench = _load_at((0.0, 0.0))
    assert check_free_moment(wrench, _ellipse(cap), MU).effective_radius_m == pytest.approx(0.13)
    with pytest.raises(InvalidSupportPolygonError, match=f"at most {cap} vertices"):
        check_free_moment(wrench, _ellipse(cap + 1), MU)
    with pytest.raises(InvalidSupportPolygonError, match=f"at most {cap} vertices"):
        check_free_moment_trajectory(wrench[None, :], _ellipse(cap + 1), MU)


# --- refused inputs ----------------------------------------------------------------


@pytest.mark.parametrize("bad", [True, np.True_, np.array(True), math.nan, math.inf, -math.inf])
def test_bool_and_non_finite_scalars_are_refused(bad: object) -> None:
    wrench = _load_at((0.0, 0.0))
    with pytest.raises(GRFContractError, match="mu"):
        check_free_moment(wrench, FOOT, cast(Any, bad))
    with pytest.raises(GRFContractError, match="tol_nm"):
        check_free_moment(wrench, FOOT, MU, tol_nm=cast(Any, bad))


@pytest.mark.parametrize("bad", [True, np.True_, math.nan, math.inf])
def test_bool_and_non_finite_entries_are_refused(bad: object) -> None:
    row: list[object] = [0.0, 0.0, FZ, 0.0, 0.0, bad]
    with pytest.raises(GRFContractError, match="wrench"):
        check_free_moment(row, FOOT, MU)
    with pytest.raises(GRFContractError, match="wrenches"):
        check_free_moment_trajectory([row], FOOT, MU)
    outline: list[list[object]] = [[-0.13, -0.05], [bad, -0.05], [0.13, 0.05]]
    with pytest.raises(InvalidSupportPolygonError, match="polygon_xy"):
        check_free_moment(_load_at((0.0, 0.0)), outline, MU)


@pytest.mark.parametrize("fz", [0.0, 5e-7, -FZ])
def test_lift_off_is_refused_rather_than_given_a_zero_bound(fz: float) -> None:
    swing = np.array([0.0, 0.0, fz, 0.0, 0.0, 0.0])
    with pytest.raises(VerticalGRFPositivityError, match="Fz"):
        check_free_moment(swing, FOOT, MU)
    with pytest.raises(VerticalGRFPositivityError, match="frame 1: Fz"):
        check_free_moment_trajectory(np.array([_load_at((0.0, 0.0)), swing]), FOOT, MU)


@pytest.mark.parametrize("empty", [[], np.zeros((0, 6)), np.zeros(6)])
def test_empty_or_flat_trajectory_is_refused(empty: object) -> None:
    with pytest.raises(GRFContractError, match="shape"):
        check_free_moment_trajectory(empty, FOOT, MU)


@pytest.mark.parametrize(
    "error",
    [
        GRFContractError,
        FreeMomentError,
        InvalidSupportPolygonError,
        SupportPolygonBoundsError,
        VerticalGRFPositivityError,
    ],
)
def test_contract_errors_are_built_from_one_message(error: type[GRFContractError]) -> None:
    """The trajectory check re-raises ``type(err)(message)`` to add the frame number."""
    assert str(error("frame 3: reason")) == "frame 3: reason"


@pytest.mark.parametrize("module", [cop_bounds, free_moment])
def test_guards_survive_python_optimised_mode(module: Any) -> None:
    tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
    assert not [node.lineno for node in ast.walk(tree) if isinstance(node, ast.Assert)]
