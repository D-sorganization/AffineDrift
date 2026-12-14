"""Exact impulse observability oracles (Epic #5968).

Time integration must preserve the instantaneous wrench account: the angular
impulse transports with the linear impulse, the pitch is shift invariant, and
a centre-of-pressure-only plate loses exactly the free-moment channel. Each
oracle rebuilds its integral from the exact polynomial it samples, or its
wrench from a chosen centre of pressure, so it does not trust the module's
arithmetic. Panel ``th_a48f2b9c13c0``.
"""

from __future__ import annotations

import pytest
import sympy as sp

from scripts.grf_observability.frames import transport
from scripts.grf_observability.impulse import (
    angular_impulse_about,
    cop_impulse,
    free_moment,
    impulse_leak,
    momentum_change,
    pitch_invariant,
    plate_cop,
    trapezoid,
)

DT = sp.Rational(1, 8)
SAMPLES = 5
GRAVITY_M_S2 = sp.Rational(981, 100)
LEAD_POINT = (sp.Rational(1, 4), sp.Rational(-3, 50), sp.Rational(1, 200))
FORCE_START = (sp.Rational(2), sp.Rational(-3), sp.Rational(5))
FORCE_SLOPE = (sp.Rational(1, 2), sp.Rational(4, 3), sp.Rational(-2, 5))
MOMENT_START = (sp.Rational(1, 5), sp.Rational(7, 3), sp.Rational(-4))
MOMENT_SLOPE = (sp.Rational(3, 2), sp.Rational(-1, 3), sp.Rational(2, 5))
COP_START = (sp.Rational(1, 10), sp.Rational(-1, 20), sp.Rational(0))
COP_SLOPE = (sp.Rational(1, 30), sp.Rational(1, 40), sp.Rational(0))
SPIN_SLOPE = sp.Rational(1, 2)


def _ramp(
    start: tuple[sp.Expr, ...], slope: tuple[sp.Expr, ...], count: int = SAMPLES
) -> list[tuple[sp.Expr, ...]]:
    """Samples of a history that is linear in the sample index."""
    return [tuple(a + b * k for a, b in zip(start, slope, strict=True)) for k in range(count)]


def _span(count: int = SAMPLES) -> sp.Expr:
    """Time from the first to the last of ``count`` samples."""
    return sp.Rational(count - 1) * DT


def _plate_history(spin_slope: sp.Expr = SPIN_SLOPE) -> tuple[list, list]:
    """Force and moment samples built from a moving CoP plus a free spin."""
    forces = _ramp(FORCE_START, FORCE_SLOPE)
    cops = _ramp(COP_START, COP_SLOPE)
    moments = []
    for index, (force, cop) in enumerate(zip(forces, cops, strict=True)):
        spin = sp.Matrix([0, 0, spin_slope * index])
        moments.append(tuple(sp.Matrix(cop).cross(sp.Matrix(force)) + spin))
    return forces, moments


def test_trapezoid_is_exact_for_a_linear_history() -> None:
    samples = _ramp(FORCE_START, FORCE_SLOPE)
    exact = sp.Matrix(
        [
            a * _span() + b * _span() ** 2 / (2 * DT)
            for a, b in zip(FORCE_START, FORCE_SLOPE, strict=True)
        ]
    )
    assert trapezoid(samples, DT) == exact


def test_input_contracts_fail_closed() -> None:
    with pytest.raises(ValueError, match="interval"):
        trapezoid([(1, 2, 3), (1, 2, 3)], 0)
    with pytest.raises(ValueError, match="two samples"):
        trapezoid([(1, 2, 3)], DT)
    with pytest.raises(ValueError, match="same width"):
        trapezoid([(1, 2, 3), (1, 2)], DT)
    with pytest.raises(ValueError, match="vertical"):
        plate_cop((1, 2, 0), (0, 0, 0))
    with pytest.raises(ValueError, match="frame"):
        impulse_leak("spacetime", [(1, 2, 3)], [(0, 0, 0)], DT)
    with pytest.raises(ValueError, match="vertical"):
        impulse_leak("3d", [(1, 2, 3), (1, 2, 0)], [(0, 0, 0)] * 2, DT)
    with pytest.raises(ValueError, match="components"):
        angular_impulse_about((1, 2), (1, 2, 3), (0, 0, 0))
    with pytest.raises(ValueError, match="mass"):
        momentum_change((1, 2, 3), 0, 1)
    with pytest.raises(ValueError, match="duration"):
        momentum_change((1, 2, 3), 1, -1)


def test_angular_impulse_about_a_point_inverts_the_wrench_transport() -> None:
    linear = trapezoid(_ramp(FORCE_START, FORCE_SLOPE), DT)
    angular = trapezoid(_ramp(MOMENT_START, MOMENT_SLOPE), DT)
    about = angular_impulse_about(angular, linear, LEAD_POINT)
    assert transport(LEAD_POINT, "3d") @ sp.Matrix.vstack(linear, about) == sp.Matrix.vstack(
        linear, angular
    )
    assert pitch_invariant(linear, about) == pitch_invariant(linear, angular)


def test_plate_cop_carries_the_horizontal_moment_and_a_centred_history_does_not_leak() -> None:
    cop = sp.Matrix([sp.Rational(1, 5), sp.Rational(-1, 10), 0])
    force, free = sp.Matrix([3, -2, 40]), sp.Matrix([0, 0, sp.Rational(7, 2)])
    moment = cop.cross(force) + free
    assert plate_cop(force, moment) == cop
    assert free_moment(force, moment, cop) == free
    forces, moments = _plate_history(spin_slope=0)
    centred = impulse_leak("3d", forces, moments, DT)
    assert not centred.leaks and centred.free_impulse == (0, 0, 0)


def test_cop_impulse_is_the_horizontal_angular_impulse() -> None:
    forces, moments = _plate_history()
    cop = cop_impulse(forces, moments, DT)
    leak = impulse_leak("3d", forces, moments, DT)
    assert cop[:2] == sp.Matrix(leak.angular_impulse)[:2]
    assert leak.cop_impulse == tuple(cop)
    assert leak.free_impulse[:2] == (0, 0)
    assert leak.leaked_components == (2,)
    assert leak.observable_components == (0, 1)
    assert sp.Matrix(leak.angular_impulse) == sp.Matrix(leak.cop_impulse) + sp.Matrix(
        leak.free_impulse
    )


def test_planar_plate_has_no_free_moment_leak() -> None:
    forces = [(2, 30), (3, 40), (1, 20), (4, 50), (2, 10)]
    moments = [(1,), (2,), (-3,), (4,), (5,)]
    leak = impulse_leak("planar", forces, moments, DT)
    assert (leak.frame, leak.leaks, leak.observable_components) == ("planar", False, (1,))
    assert leak.free_impulse == (0, 0, 0)
    assert leak.cop_impulse == leak.angular_impulse


def test_momentum_change_adds_the_weight_impulse() -> None:
    plate = sp.Matrix([3, -4, 500])
    mass, duration = sp.Integer(80), sp.Rational(1, 4)
    change = momentum_change(plate, mass, duration)
    assert change - plate == sp.Matrix([0, 0, -mass * GRAVITY_M_S2 * duration])
    vertical_only = sp.Matrix([0, 0, plate[2]])
    assert momentum_change(vertical_only, mass, duration)[:2] == [0, 0]
