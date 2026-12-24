"""Ground-reaction selectors of the UpstreamDrift lower-body fixture, re-derived exactly.

The fixture of @tbl-grf-fixture is a floating root with two arms welded to a
club and rigid point feet fixed to the root. Its free null space splits into
the weld grip family and the contact family: the grip closure is invariant
under root motion, and point forces on frozen feet load only the six root rows.
So for a selector ``E`` of the stacked point forces ``f`` (``fx fy fz`` per
point), ``rank(E_x N) = rank(E N_c)`` with ``N_c`` spanning the null space of
the root load map ``G f``, and the free nullity is the weld family plus
``dim N_c``. The geometry and selector rows are the rational ones of
UpstreamDrift ``spatial_counts.py`` and ``lower_body_counts.py`` at the pinned
commit (ground normal world ``z``, root at the origin).

Article: @tbl-grf-fixture in ``articles/grf-observability-and-loop-decoupling.qmd``.
"""

from __future__ import annotations

import sympy as sp

from scripts.grf_observability.constants import FRAME_3D
from scripts.grf_observability.frames import lever_arm, transport
from scripts.grf_observability.grip import WELD, published_closure_families

Point = tuple[sp.Expr, sp.Expr, sp.Expr]

FIXTURE_LAYOUT = "fixture"
# Both feet's second point offset along world x: parallel foot lines (non-generic).
PARALLEL_LAYOUT = "parallel"
LAYOUTS = (FIXTURE_LAYOUT, PARALLEL_LAYOUT)
POINTS_PER_FOOT = (1, 2)
FIXTURE_SELECTORS = (
    "net_wrench",
    "normal_load_per_foot",
    "force_per_foot",
    "all_point_forces",
    "vertical_per_foot",
    "vertical_per_foot_sensing_depth",
)
# Per-foot six-component plate: the derived count, not a row of the fixture table.
WRENCH_PER_FOOT = "wrench_per_foot"
SELECTORS = (*FIXTURE_SELECTORS, WRENCH_PER_FOOT)
ROOT: Point = (sp.Integer(0), sp.Integer(0), sp.Integer(0))
FOOT_POINTS: tuple[Point, Point] = (
    (sp.Rational(1, 5), sp.Rational(1, 10), sp.Integer(-1)),
    (sp.Rational(-3, 10), sp.Rational(-1, 5), sp.Integer(-1)),
)
SECOND_OFFSETS: dict[str, tuple[Point, Point]] = {
    FIXTURE_LAYOUT: (
        (sp.Rational(1, 5), sp.Rational(1, 5), sp.Integer(0)),
        (sp.Rational(1, 5), sp.Rational(-1, 10), sp.Integer(0)),
    ),
    PARALLEL_LAYOUT: (
        (sp.Rational(1, 5), sp.Integer(0), sp.Integer(0)),
        (sp.Rational(1, 5), sp.Integer(0), sp.Integer(0)),
    ),
}
SENSING_DEPTH = sp.Rational(1, 50)
COP_FRACTION = sp.Rational(1, 3)


def require_inputs(selector: str, points_per_foot: int, layout: str) -> None:
    """Preconditions: a known selector, one or two points per foot, a known layout."""
    if selector not in SELECTORS:
        raise ValueError(f"selector must be one of {SELECTORS}, got {selector!r}")
    if isinstance(points_per_foot, bool) or points_per_foot not in POINTS_PER_FOOT:
        raise ValueError(
            f"points_per_foot must be one of {POINTS_PER_FOOT}, got {points_per_foot!r}"
        )
    if layout not in LAYOUTS:
        raise ValueError(f"layout must be one of {LAYOUTS}, got {layout!r}")


def removed(selector: str, points_per_foot: int, layout: str = FIXTURE_LAYOUT) -> int:
    """Unknowns the selector removes: ``rank(E N_c)``, exact over the rationals.

    Postcondition: ``0 <= removed <= dim N_c``, so no selector reaches the grip family.
    """
    require_inputs(selector, points_per_foot, layout)
    feet = _feet(points_per_foot, layout)
    null = _contact_null(feet)
    reduction = int((_selector(selector, feet) * null).rank())
    if not 0 <= reduction <= null.cols:
        raise ValueError(f"reduction {reduction} outside the contact family of {null.cols}")
    return reduction


def free_nullity(points_per_foot: int, layout: str = FIXTURE_LAYOUT) -> int:
    """Weld grip family plus the contact family ``dim N_c`` (7 and 12 at the fixture)."""
    require_inputs(FIXTURE_SELECTORS[0], points_per_foot, layout)
    grip = published_closure_families()[WELD]
    return grip + int(_contact_null(_feet(points_per_foot, layout)).cols)


def _feet(points_per_foot: int, layout: str) -> tuple[tuple[Point, ...], ...]:
    """Contact points of each foot: the foot point, then its offset second point."""
    if points_per_foot == 1:
        return tuple((point,) for point in FOOT_POINTS)
    pairs = zip(FOOT_POINTS, SECOND_OFFSETS[layout], strict=True)
    return tuple((point, _shift(point, offset)) for point, offset in pairs)


def _shift(point: Point, offset: Point) -> Point:
    return (point[0] + offset[0], point[1] + offset[1], point[2] + offset[2])


def _force_columns(point: Point) -> sp.Matrix:
    """Wrench about the root of a unit force at ``point`` (6 x 3)."""
    return transport(lever_arm(point, ROOT), FRAME_3D)[:, :3]


def _load_map(points: tuple[Point, ...]) -> sp.Matrix:
    return sp.Matrix.hstack(*(_force_columns(point) for point in points))


def _contact_null(feet: tuple[tuple[Point, ...], ...]) -> sp.Matrix:
    load = _load_map(sum(feet, ()))
    return sp.Matrix.hstack(sp.zeros(load.cols, 0), *load.nullspace())


def _selector(selector: str, feet: tuple[tuple[Point, ...], ...]) -> sp.Matrix:
    """Selector rows over the stacked point forces, one row block per foot."""
    if selector == "net_wrench":
        return _load_map(sum(feet, ()))
    if selector == "all_point_forces":
        return sp.eye(3 * len(sum(feet, ())))
    return sp.diag(*(_foot_rows(selector, foot) for foot in feet))


def _foot_rows(selector: str, foot: tuple[Point, ...]) -> sp.Matrix:
    force_sum = sp.Matrix.hstack(*(sp.eye(3) for _point in foot))
    if selector == "normal_load_per_foot":
        return force_sum[2, :]
    if selector == "force_per_foot":
        return force_sum
    if selector == WRENCH_PER_FOOT:
        return _load_map(foot)
    depth = SENSING_DEPTH if selector == "vertical_per_foot_sensing_depth" else 0
    return _vertical_rows(foot, depth)


def _vertical_rows(foot: tuple[Point, ...], depth: sp.Expr) -> sp.Matrix:
    """Normal load and two CoP moment rows of a vertical-cell plate ``depth`` below.

    The CoP is the contact point, or one third of the way from the first to the
    second contact, dropped onto the sensing plane. Each moment row is
    ``sum_k (r_k . t_i) f_kz - (r_k . n) f_ki`` with ``r_k = p_k - c'``.
    """
    first = foot[0]
    shift = (0, 0, 0) if len(foot) == 1 else lever_arm(foot[1], first)
    cop = tuple(first[i] + COP_FRACTION * shift[i] - (depth if i == 2 else 0) for i in range(3))
    rows = sp.zeros(3, 3 * len(foot))
    for k, point in enumerate(foot):
        arm = lever_arm(point, cop)
        rows[0, 3 * k + 2] = 1
        for i in (0, 1):
            rows[1 + i, 3 * k + 2] = arm[i]
            rows[1 + i, 3 * k + i] = -arm[2]
    return rows
