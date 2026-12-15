"""Exact impulse observability: what time integration preserves.

The instantaneous wrench counts of @eq-grf_channel_accounting survive
integration almost unchanged. A force history gives the free linear impulse
``J = int F dt``; a moment history gives the angular impulse ``H_O = int M_O dt``
about a fixed origin ``O``. Moving the reference to a point ``p`` transports the
pair exactly as a wrench, ``H_p = H_O - p x J``, so the pitch ``J . H`` is shift
invariant. A centre-of-pressure plate loses exactly the free moment about the
vertical: in space the vertical angular impulse leaks while the horizontal one
is the CoP-path integral, and in the plane the single moment channel *is* the
CoP moment. The impulse-momentum identity ``Delta p = J_plate - m g T z`` then
shows that a vertical-only plate determines only the vertical momentum change.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

import sympy as sp

from scripts.grf_observability.constants import FRAME_PLANAR
from scripts.grf_observability.frames import require_frame

VECTOR_DIM = 3
VERTICAL = 2
PLANAR_FORCE_DIM = 2
PLANAR_MOMENT_DIM = 1
STANDARD_GRAVITY = sp.Rational(981, 100)  # m / s**2


@dataclass(frozen=True)
class ImpulseLeak:
    """Angular impulse of a plate history split into CoP path and free moment.

    Components follow the spatial convention ``(x, y, z)`` even for the planar
    plate, whose single moment channel is embedded as ``moment_y``.
    """

    frame: str
    angular_impulse: tuple[sp.Expr, ...]
    cop_impulse: tuple[sp.Expr, ...]
    free_impulse: tuple[sp.Expr, ...]

    @property
    def leaked_components(self) -> tuple[int, ...]:
        """Moment components the CoP path cannot account for."""
        return tuple(index for index, value in enumerate(self.free_impulse) if value != 0)

    @property
    def observable_components(self) -> tuple[int, ...]:
        """Nonzero moment components fully carried by the CoP path."""
        return tuple(
            index
            for index, value in enumerate(self.angular_impulse)
            if value != 0 and self.free_impulse[index] == 0
        )

    @property
    def leaks(self) -> bool:
        """Whether any moment component escapes the CoP measurement."""
        return bool(self.leaked_components)


def trapezoid(samples: Iterable[Iterable[sp.Expr]], dt: sp.Expr) -> sp.Matrix:
    """Trapezoidal integral of a uniformly sampled vector history.

    Preconditions: a positive finite ``dt``, at least two samples, and every
    sample a non-empty row of the same width. Postcondition: exact for any
    history linear in the sample index.
    """
    interval = _require_positive(dt, "sample interval")
    if interval.is_finite is not True:
        raise ValueError(f"sample interval must be finite, got {dt!r}")
    rows = [list(sample) for sample in samples]
    if len(rows) < 2:
        raise ValueError(f"trapezoid needs at least two samples, got {len(rows)}")
    width = len(rows[0])
    if width == 0 or any(len(row) != width for row in rows):
        raise ValueError("every sample must be a non-empty row of the same width")
    columns = [sp.Matrix(row) for row in rows]
    total = sp.zeros(width, 1)
    for left, right in zip(columns[:-1], columns[1:], strict=True):
        total += (left + right) / 2
    return sp.simplify(total * interval)


def angular_impulse_about(
    angular: Iterable[sp.Expr], linear: Iterable[sp.Expr], point: Iterable[sp.Expr]
) -> sp.Matrix:
    """Angular impulse about ``point``, given it about the origin: ``H_p = H - p x J``.

    This is the inverse of ``frames.transport``, which maps a wrench expressed
    at ``point`` back to the origin. Preconditions: three-component vectors.
    Postcondition: the pitch ``J . H`` is unchanged.
    """
    moment = _require_vector(angular, "angular impulse")
    impulse = _require_vector(linear, "linear impulse")
    reference = _require_vector(point, "reference point")
    shifted = sp.simplify(moment - reference.cross(impulse))
    if pitch_invariant(impulse, shifted) != pitch_invariant(impulse, moment):
        raise ValueError("origin shift must preserve the pitch of the impulse pair")
    return shifted


def pitch_invariant(linear: Iterable[sp.Expr], angular: Iterable[sp.Expr]) -> sp.Expr:
    """Shift-invariant scalar ``J . H`` of an impulse pair."""
    impulse = _require_vector(linear, "linear impulse")
    moment = _require_vector(angular, "angular impulse")
    return (impulse.T * moment)[0]


def plate_cop(force: Iterable[sp.Expr], moment: Iterable[sp.Expr]) -> sp.Matrix:
    """Centre of pressure on the plate surface ``z = 0``.

    ``r = (-M_y / F_z, M_x / F_z, 0)``. Precondition: ``F_z != 0``.
    Postcondition: ``r x F`` reproduces the first two moment components.
    """
    load = _require_vector(force, "force")
    couple = _require_vector(moment, "moment")
    if load[VERTICAL] == 0:
        raise ValueError(f"centre of pressure needs a nonzero vertical force, got {load[VERTICAL]}")
    cop = sp.Matrix([-couple[1] / load[VERTICAL], couple[0] / load[VERTICAL], 0])
    if cop.cross(load)[:VERTICAL] != couple[:VERTICAL]:
        raise ValueError("centre of pressure must reproduce the horizontal moment")
    return cop


def free_moment(
    force: Iterable[sp.Expr], moment: Iterable[sp.Expr], cop: Iterable[sp.Expr]
) -> sp.Matrix:
    """Moment the CoP couple leaves over: ``M - r x F``, vertical at the CoP."""
    load = _require_vector(force, "force")
    couple = _require_vector(moment, "moment")
    reference = _require_vector(cop, "centre of pressure")
    return sp.simplify(couple - reference.cross(load))


def cop_impulse(
    forces: Iterable[Iterable[sp.Expr]], moments: Iterable[Iterable[sp.Expr]], dt: sp.Expr
) -> sp.Matrix:
    """Integral of ``r_cop x F`` over a uniformly sampled spatial plate history."""
    force_rows, moment_rows = _plate_rows("3d", forces, moments)
    return _cop_integral(force_rows, moment_rows, dt)


def impulse_leak(
    frame: str,
    forces: Iterable[Iterable[sp.Expr]],
    moments: Iterable[Iterable[sp.Expr]],
    dt: sp.Expr,
) -> ImpulseLeak:
    """Split a plate's angular impulse into CoP-path and free-moment parts.

    The planar plate is embedded as ``(F_x, F_z, M_y) -> (F_x, 0, F_z, 0, M_y, 0)``,
    where the single moment channel is the CoP moment itself.
    """
    checked = require_frame(frame)
    force_rows, moment_rows = _plate_rows(checked, forces, moments)
    cop = _cop_integral(force_rows, moment_rows, dt)
    angular = trapezoid(moment_rows, dt)
    free = sp.simplify(angular - cop)
    if checked == FRAME_PLANAR and free != sp.zeros(VECTOR_DIM, 1):
        raise ValueError("the planar plate has no free-moment channel")
    return ImpulseLeak(
        frame=checked,
        angular_impulse=tuple(angular),
        cop_impulse=tuple(cop),
        free_impulse=tuple(free),
    )


def momentum_change(
    plate_impulse: Iterable[sp.Expr],
    mass: sp.Expr,
    duration: sp.Expr,
    gravity: sp.Expr = STANDARD_GRAVITY,
) -> sp.Matrix:
    """Momentum change ``Delta p = J_plate - m g T z`` over a stance.

    Preconditions: a three-component plate impulse and positive mass,
    duration and gravity. Postcondition: a vertical-only plate leaves the
    horizontal change exactly zero.
    """
    impulse = _require_vector(plate_impulse, "plate impulse")
    load = _require_positive(mass, "mass")
    span = _require_positive(duration, "duration")
    field = _require_positive(gravity, "gravity")
    return sp.simplify(impulse - sp.Matrix([0, 0, load * field * span]))


def _cop_integral(
    force_rows: list[list[sp.Expr]], moment_rows: list[list[sp.Expr]], dt: sp.Expr
) -> sp.Matrix:
    couples = [
        tuple(plate_cop(force, moment).cross(sp.Matrix(force)))
        for force, moment in zip(force_rows, moment_rows, strict=True)
    ]
    return trapezoid(couples, dt)


def _plate_rows(
    frame: str, forces: Iterable[Iterable[sp.Expr]], moments: Iterable[Iterable[sp.Expr]]
) -> tuple[list[list[sp.Expr]], list[list[sp.Expr]]]:
    """Validate paired histories and embed the planar wrench in spatial order."""
    force_rows = [list(row) for row in forces]
    moment_rows = [list(row) for row in moments]
    if len(force_rows) != len(moment_rows):
        raise ValueError("force and moment histories must have the same length")
    if frame == FRAME_PLANAR:
        return (
            [list(_embed_planar_force(row)) for row in force_rows],
            [list(_embed_planar_moment(row)) for row in moment_rows],
        )
    return (
        [list(_require_vector(row, "force")) for row in force_rows],
        [list(_require_vector(row, "moment")) for row in moment_rows],
    )


def _embed_planar_force(force: Iterable[sp.Expr]) -> sp.Matrix:
    """Planar force ``(F_x, F_z)`` in the spatial order ``(F_x, 0, F_z)``."""
    row = _require_vector(force, "planar force", PLANAR_FORCE_DIM)
    return sp.Matrix([row[0], 0, row[1]])


def _embed_planar_moment(moment: Iterable[sp.Expr]) -> sp.Matrix:
    """Planar moment ``(M_y,)`` in the spatial order ``(0, M_y, 0)``."""
    row = _require_vector(moment, "planar moment", PLANAR_MOMENT_DIM)
    return sp.Matrix([0, row[0], 0])


def _require_vector(value: Iterable[sp.Expr], label: str, length: int = VECTOR_DIM) -> sp.Matrix:
    entries = list(value)
    if len(entries) != length:
        raise ValueError(f"{label} must have {length} components, got {len(entries)}")
    return sp.Matrix(entries)


def _require_positive(value: sp.Expr, label: str) -> sp.Expr:
    checked = sp.sympify(value)
    if checked.is_positive is not True:
        raise ValueError(f"{label} must be positive, got {value!r}")
    return checked
