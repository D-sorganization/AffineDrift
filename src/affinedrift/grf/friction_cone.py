"""Coulomb friction-cone gate for a ground wrench (#5968).

Third of the article's one-sided contact checks, next to ``Fz >= 0`` and the
centre of pressure inside the support polygon (``cop_bounds``). A foot wrench
is admissible only if its tangential force fits inside the cone
``hypot(Fx, Fy) <= mu * Fz``. Like the other checks it bounds the indeterminate
loop family without reducing its dimension.

SI units: forces in N, moments in N*m; ``w = [Fx, Fy, Fz, Mx, My, Mz]``. The
cone ignores the moments; the free moment ``Mz`` is a separate, declared limit.
Guards are ``if ...: raise`` (never ``assert``), so ``python -O`` cannot elide them.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .cop_bounds import (
    FloatArray,
    GRFContractError,
    VerticalGRFPositivityError,
    _as_float64,
    _holds_bool,
)

__all__ = [
    "DEFAULT_MIN_FZ_N",
    "MAX_MU",
    "MAX_TOL_N",
    "FrictionConeError",
    "FrictionConeResult",
    "check_friction_cone",
    "check_friction_cone_trajectory",
]

DEFAULT_MIN_FZ_N = 1e-6
# ``tol_n`` is numerical slack for a wrench on the cone, never a physical
# relaxation: above 1 mN a tolerance could admit any shear and switch the gate off.
MAX_TOL_N = 1e-3
# Shoe/turf and shoe/mat friction coefficients sit well below 2; 10 bounds any
# plausible contact while still refusing a cone wide enough to accept all shear.
MAX_MU = 10.0
_WRENCH_DIM = 6
_FX, _FY, _FZ = 0, 1, 2


class FrictionConeError(GRFContractError):
    """Raised when the tangential ground force leaves the Coulomb cone."""


@dataclass(frozen=True)
class FrictionConeResult:
    """Shear, cone limit ``mu * Fz``, signed margin (>= -tol) and shear/limit ratio."""

    shear_n: float
    limit_n: float
    margin_n: float
    utilisation: float


def _real(value: object, name: str, *, positive: bool, upper: float | None = None) -> float:
    """Return a finite non-bool real; ``> 0`` when ``positive`` else ``>= 0``; ``<= upper``."""
    if _holds_bool(value) or not isinstance(value, int | float):
        raise GRFContractError(f"{name} must be a real number, got {value!r}")
    try:
        number = float(value)
    except OverflowError as err:
        raise GRFContractError(f"{name} must be finite, got {value!r}") from err
    if not math.isfinite(number) or number < 0.0 or (positive and number == 0.0):
        bound = "> 0" if positive else ">= 0"
        raise GRFContractError(f"{name} must be finite and {bound}, got {value!r}")
    if upper is not None and number > upper:
        raise GRFContractError(f"{name} must be <= {upper}, got {value!r}")
    return number


def _scalars(mu: object, min_fz_n: object, tol_n: object) -> tuple[float, float, float]:
    """Validate ``(mu, min_fz_n, tol_n)`` once for both entry points."""
    return (
        _real(mu, "mu", positive=True, upper=MAX_MU),
        _real(min_fz_n, "min_fz_n", positive=True),
        _real(tol_n, "tol_n", positive=False, upper=MAX_TOL_N),
    )


def _check_row(wrench: FloatArray, mu: float, min_fz: float, tol: float) -> FrictionConeResult:
    """Check one validated wrench against the Coulomb cone; caller validates inputs."""
    fz = float(wrench[_FZ])
    if fz < min_fz:
        raise VerticalGRFPositivityError(
            f"Fz must be >= min_fz_n ({min_fz} N) before the friction cone applies, got {fz} N"
        )
    shear = math.hypot(float(wrench[_FX]), float(wrench[_FY]))
    limit = mu * fz
    if not math.isfinite(shear) or not math.isfinite(limit) or limit == 0.0:
        raise GRFContractError(
            f"friction cone limit must be finite and > 0, got shear {shear} N, limit {limit} N"
        )
    margin = limit - shear
    if margin < -tol:
        raise FrictionConeError(
            f"tangential force {shear} N leaves the friction cone mu*Fz = {limit} N "
            f"(margin {margin} N, tol_n {tol} N)"
        )
    utilisation = shear / limit
    if not math.isfinite(utilisation):
        raise GRFContractError(
            f"friction cone utilisation must be finite, got shear {shear} N, limit {limit} N"
        )
    return FrictionConeResult(
        shear_n=shear, limit_n=limit, margin_n=margin, utilisation=utilisation
    )


def check_friction_cone(
    wrench: object,
    mu: float,
    *,
    min_fz_n: float = DEFAULT_MIN_FZ_N,
    tol_n: float = 0.0,
) -> FrictionConeResult:
    """Verify ``hypot(Fx, Fy) <= mu * Fz + tol_n`` for one ground wrench.

    Preconditions: a finite numeric 6-wrench (bool rejected), ``0 < mu <= MAX_MU``,
    ``min_fz_n > 0`` and ``0 <= tol_n <= MAX_TOL_N``, all finite. ``Fz < min_fz_n``
    raises ``VerticalGRFPositivityError`` first. Postconditions: ``margin_n >= -tol_n``
    and every result field is finite.
    The input is not mutated.
    """
    friction, min_fz, tol = _scalars(mu, min_fz_n, tol_n)
    row = _as_float64(wrench, "wrench")
    if row.shape != (_WRENCH_DIM,):
        raise GRFContractError(f"wrench must have shape ({_WRENCH_DIM},), got {row.shape}")
    return _check_row(row, friction, min_fz, tol)


def check_friction_cone_trajectory(
    wrenches: object,
    mu: float,
    *,
    min_fz_n: float = DEFAULT_MIN_FZ_N,
    tol_n: float = 0.0,
) -> list[FrictionConeResult]:
    """Check every row of a ``(T, 6)`` wrench series in order; fail on the first breach."""
    friction, min_fz, tol = _scalars(mu, min_fz_n, tol_n)
    series = _as_float64(wrenches, "wrenches")
    if series.ndim != 2 or series.shape[1] != _WRENCH_DIM or series.shape[0] < 1:
        raise GRFContractError(
            f"wrenches must have shape (T, {_WRENCH_DIM}) with T >= 1, got {series.shape}"
        )
    results: list[FrictionConeResult] = []
    for frame, row in enumerate(series):
        try:
            results.append(_check_row(row, friction, min_fz, tol))
        except GRFContractError as err:
            raise type(err)(f"frame {frame}: {err}") from err
    return results
