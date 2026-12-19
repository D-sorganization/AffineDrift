"""Coulomb friction-cone gate for a ground wrench (#5968, article claim 4).

The article lists three one-sided contact checks for each foot: ``Fz >= 0``,
a centre of pressure inside the support polygon, and a tangential force inside
the Coulomb friction cone. The first two are executable in ``cop_bounds``; the
third existed only as a boolean flag in the sympy demo ``leak.py``. These tests
pin a typed, fail-closed validator for the cone.

Wrench ``w = [Fx, Fy, Fz, Mx, My, Mz]`` in N and N*m; the cone is
``hypot(Fx, Fy) <= mu * Fz`` with ``mu > 0`` and ``Fz >= min_fz_n``.
"""

from __future__ import annotations

import math
from typing import Any, cast

import numpy as np
import pytest

from src.affinedrift.grf.cop_bounds import GRFContractError, VerticalGRFPositivityError
from src.affinedrift.grf.friction_cone import (
    FrictionConeError,
    FrictionConeResult,
    check_friction_cone,
    check_friction_cone_trajectory,
)

MU = 0.6
# Shear 3-4-5 triangle: |F_t| = 50 N, Fz = 100 N -> utilisation 50 / 60.
INSIDE = np.array([30.0, 40.0, 100.0, 1.0, -2.0, 0.5])
# |F_t| = 100 N > 0.6 * 100 N.
OUTSIDE = np.array([60.0, 80.0, 100.0, 0.0, 0.0, 0.0])
# Exactly on the cone: |F_t| = 60 N = 0.6 * 100 N.
ON_CONE = np.array([36.0, 48.0, 100.0, 0.0, 0.0, 0.0])


def test_inside_wrench_returns_margin_and_utilisation() -> None:
    result = check_friction_cone(INSIDE, MU)
    assert isinstance(result, FrictionConeResult)
    assert result.shear_n == pytest.approx(50.0)
    assert result.limit_n == pytest.approx(60.0)
    assert result.margin_n == pytest.approx(10.0)
    assert result.utilisation == pytest.approx(50.0 / 60.0)


def test_wrench_on_the_cone_boundary_passes_with_zero_margin() -> None:
    result = check_friction_cone(ON_CONE, MU)
    assert result.margin_n == pytest.approx(0.0, abs=1e-12)
    assert result.utilisation == pytest.approx(1.0)


def test_wrench_outside_the_cone_is_rejected() -> None:
    with pytest.raises(FrictionConeError, match="friction cone"):
        check_friction_cone(OUTSIDE, MU)


def test_friction_cone_error_is_a_grf_contract_error() -> None:
    assert issubclass(FrictionConeError, GRFContractError)


def test_tolerance_admits_a_small_overshoot_only() -> None:
    overshoot = ON_CONE + np.array([1e-7, 0.0, 0.0, 0.0, 0.0, 0.0])
    assert check_friction_cone(overshoot, MU, tol_n=1e-6).margin_n < 0.0
    with pytest.raises(FrictionConeError):
        check_friction_cone(overshoot, MU, tol_n=0.0)


def test_pure_vertical_load_has_zero_utilisation() -> None:
    result = check_friction_cone(np.array([0.0, 0.0, 700.0, 0.0, 0.0, 0.0]), MU)
    assert result.shear_n == 0.0
    assert result.utilisation == 0.0


@pytest.mark.parametrize("fz", [0.0, -1.0, 1e-9])
def test_unloaded_or_pulling_foot_is_rejected_before_the_cone(fz: float) -> None:
    with pytest.raises(VerticalGRFPositivityError):
        check_friction_cone(np.array([0.0, 0.0, fz, 0.0, 0.0, 0.0]), MU)


@pytest.mark.parametrize(
    "mu", [0.0, -0.5, math.nan, math.inf, -math.inf, True, False, np.True_, "0.6", None]
)
def test_invalid_mu_is_rejected(mu: object) -> None:
    with pytest.raises(GRFContractError):
        check_friction_cone(INSIDE, cast(Any, mu))


@pytest.mark.parametrize("tol", [-1e-9, math.nan, math.inf, True, np.False_])
def test_invalid_tolerance_is_rejected(tol: object) -> None:
    with pytest.raises(GRFContractError):
        check_friction_cone(INSIDE, MU, tol_n=cast(Any, tol))


@pytest.mark.parametrize(
    "bad",
    [
        np.array([0.0, 0.0, math.nan, 0.0, 0.0, 0.0]),
        np.array([math.inf, 0.0, 100.0, 0.0, 0.0, 0.0]),
        np.array([]),
        np.zeros(5),
        np.zeros((1, 6)),
        np.array([False, False, True, False, False, False]),
        [0.0, 0.0, True, 0.0, 0.0, 0.0],
        "not a wrench",
        None,
    ],
    ids=["nan", "inf", "empty", "short", "2d", "bool_array", "mixed_bool", "str", "none"],
)
def test_malformed_wrench_is_rejected(bad: object) -> None:
    with pytest.raises(GRFContractError):
        check_friction_cone(cast(Any, bad), MU)


def test_input_wrench_is_not_mutated() -> None:
    wrench = INSIDE.copy()
    check_friction_cone(wrench, MU)
    np.testing.assert_array_equal(wrench, INSIDE)


def test_trajectory_checks_every_frame_in_order() -> None:
    results = check_friction_cone_trajectory(np.vstack([INSIDE, ON_CONE]), MU)
    assert [round(r.utilisation, 12) for r in results] == [round(50.0 / 60.0, 12), 1.0]


def test_trajectory_names_the_first_failing_frame() -> None:
    with pytest.raises(FrictionConeError, match="frame 1"):
        check_friction_cone_trajectory(np.vstack([INSIDE, OUTSIDE, OUTSIDE]), MU)


@pytest.mark.parametrize(
    "bad",
    [np.empty((0, 6)), np.zeros(6), np.zeros((2, 5)), np.full((1, 6), math.nan)],
    ids=["empty", "1d", "wrong_width", "nan"],
)
def test_malformed_trajectory_is_rejected(bad: np.ndarray) -> None:
    with pytest.raises(GRFContractError):
        check_friction_cone_trajectory(bad, MU)


def test_guards_survive_python_optimise_flag() -> None:
    """Guards must be ``if ...: raise`` so ``python -O`` cannot elide them."""
    import inspect

    from src.affinedrift.grf import friction_cone

    assert "assert " not in inspect.getsource(friction_cone)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"mu": 10**400},
        {"mu": MU, "tol_n": 10**400},
        {"mu": MU, "min_fz_n": 10**400},
    ],
    ids=["mu_huge_int", "tol_huge_int", "min_fz_huge_int"],
)
def test_huge_int_scalars_raise_contract_error_not_overflow(kwargs: dict[str, object]) -> None:
    """A huge int is out of float range; it must not escape as OverflowError."""
    with pytest.raises(GRFContractError):
        check_friction_cone(INSIDE, cast(Any, kwargs.pop("mu")), **cast(Any, kwargs))


def test_limit_underflowing_to_zero_is_a_contract_error() -> None:
    """mu * Fz underflowing to 0.0 must not divide by zero for utilisation."""
    wrench = np.array([0.0, 0.0, 1e-6, 0.0, 0.0, 0.0])
    with pytest.raises(GRFContractError):
        check_friction_cone(wrench, 5e-324)


def test_limit_overflowing_to_inf_is_a_contract_error() -> None:
    """mu * Fz overflowing to inf must fail closed, not pass with margin inf."""
    wrench = np.array([3e307, 4e307, 1e308, 0.0, 0.0, 0.0])
    with pytest.raises(GRFContractError):
        check_friction_cone(wrench, 1e308)


@pytest.mark.parametrize("opaque", [None, object()], ids=["none", "object"])
def test_opaque_scalar_wrench_raises_a_contract_error_not_recursion(opaque: object) -> None:
    """Regression: ``_holds_bool`` recursed forever on a non-iterable scalar.

    ``compute_cop(None)`` raised ``RecursionError`` on main at 0e3d8de, so every
    GRF validator that shares ``_holds_bool`` leaked a non-contract exception.
    """
    from src.affinedrift.grf.cop_bounds import compute_cop

    with pytest.raises(GRFContractError):
        compute_cop(cast(Any, opaque))
    with pytest.raises(GRFContractError):
        check_friction_cone(cast(Any, opaque), MU)


def test_tolerance_ceiling_is_declared_and_pinned() -> None:
    """tol_n is numerical slack only: a declared 1 mN ceiling, not a gate switch."""
    from src.affinedrift.grf import friction_cone as fc

    assert fc.MAX_TOL_N == 1e-3
    assert check_friction_cone(INSIDE, MU, tol_n=fc.MAX_TOL_N).margin_n == pytest.approx(10.0)


@pytest.mark.parametrize("tol", [1.0000001e-3, 1.0, 1e300, 1e301])
def test_tolerance_above_the_ceiling_is_rejected_in_both_entry_points(tol: float) -> None:
    huge_shear = np.array([1e9, 0.0, 1.0, 0.0, 0.0, 0.0])
    for call in (
        lambda: check_friction_cone(huge_shear, 0.5, tol_n=tol),
        lambda: check_friction_cone_trajectory(huge_shear[None, :], 0.5, tol_n=tol),
    ):
        with pytest.raises(GRFContractError, match="tol_n must be") as info:
            call()
        assert not isinstance(info.value, FrictionConeError)


def test_mu_above_the_ceiling_is_rejected_in_both_entry_points() -> None:
    from src.affinedrift.grf import friction_cone as fc

    assert check_friction_cone(INSIDE, fc.MAX_MU).limit_n == pytest.approx(100.0 * fc.MAX_MU)
    for mu in (fc.MAX_MU * (1.0 + 1e-12), 1e6):
        with pytest.raises(GRFContractError, match="mu must be"):
            check_friction_cone(INSIDE, mu)
        with pytest.raises(GRFContractError, match="mu must be"):
            check_friction_cone_trajectory(INSIDE[None, :], mu)


def test_utilisation_overflowing_to_inf_is_a_contract_error() -> None:
    """A subnormal cone limit inside the allowed slack must not report inf utilisation."""
    tiny = np.array([1e-3, 0.0, 1e-323, 0.0, 0.0, 0.0])
    with pytest.raises(GRFContractError, match="utilisation"):
        check_friction_cone(tiny, 0.5, min_fz_n=1e-323, tol_n=1e-3)
    with pytest.raises(GRFContractError, match="utilisation"):
        check_friction_cone_trajectory(tiny[None, :], 0.5, min_fz_n=1e-323, tol_n=1e-3)
