"""Free-moment gate for a ground wrench (#5968).

Fourth of the article's one-sided foot checks, next to ``Fz >= 0``, the centre of
pressure (``cop_bounds``) and the friction cone (``friction_cone``). A vertical
moment that remains at the centre of pressure ``p`` can only come from friction
acting at a distance from ``p``, so dry friction bounds it by

    |Mz_free| <= mu * Fz * rho(p),

where ``rho(p)`` is the largest load-weighted mean of ``|r - p|`` over non-negative
pressure distributions on the support polygon with centroid ``p``. ``|r - p|`` is
convex, so the maximum loads vertices only, and three of them are always enough.

The bound is necessary, not sufficient: it does not couple the free moment to the
shear that the friction cone has already spent.

SI units: forces in N, moments in N*m, coordinates in m. Frame: right-handed, Z up,
ground plane z = 0. Guards are ``if ...: raise``, so ``python -O`` cannot elide them.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from itertools import combinations

import numpy as np

from .cop_bounds import (
    FloatArray,
    GRFContractError,
    _as_float64,
    _bounded_real_scalar,
    _validated_polygon_ccw,
    assert_cop_in_support_polygon,
)
from .friction_cone import DEFAULT_MIN_FZ_N, MAX_MU

__all__ = [
    "MAX_TOL_NM",
    "FreeMomentError",
    "FreeMomentResult",
    "check_free_moment",
    "check_free_moment_trajectory",
]

# Numerical slack for a moment on the bound, never a physical relaxation.
MAX_TOL_NM = 1e-3
# Round-off slack on the load shares of a centre of pressure lying on an edge.
_SHARE_TOL = 1e-6
_WRENCH_DIM = 6


class FreeMomentError(GRFContractError):
    """Raised when the free moment exceeds what patch friction can supply."""


@dataclass(frozen=True)
class FreeMomentResult:
    """Signed free moment, its bound ``mu * Fz * rho``, and how much of it is used."""

    free_moment_nm: float
    effective_radius_m: float
    limit_nm: float
    margin_nm: float
    utilisation: float


def _effective_radius(cop: FloatArray, polygon: FloatArray) -> float:
    """Return ``rho(cop)`` in metres for a validated counter-clockwise polygon."""
    corners = np.array(list(combinations(range(len(polygon)), 3)))
    arms = polygon[corners] - cop
    cross = arms[:, :, 0] * np.roll(arms[:, :, 1], -1, axis=1)
    cross -= arms[:, :, 1] * np.roll(arms[:, :, 0], -1, axis=1)
    # cross[:, k] spans vertices k and k+1, so it is the load share of vertex k+2.
    shares = np.roll(cross, 2, axis=1) / np.sum(cross, axis=1, keepdims=True)
    holds_cop = np.all(shares >= -_SHARE_TOL, axis=1)
    if not np.any(holds_cop):
        raise GRFContractError("no vertex loads reproduce the centre of pressure")
    weights = np.clip(shares[holds_cop], 0.0, None)
    means = np.sum(weights * np.linalg.norm(arms[holds_cop], axis=2), axis=1)
    return float(np.max(means))


def _check_row(wrench: FloatArray, polygon: FloatArray, mu: float, tol: float) -> FreeMomentResult:
    """Check one wrench against validated scalars and a validated polygon."""
    contact = assert_cop_in_support_polygon(wrench, polygon, min_fz_n=DEFAULT_MIN_FZ_N)
    x_cop, y_cop = (float(value) for value in contact.cop_xy)
    free = float(wrench[5]) - x_cop * float(wrench[1]) + y_cop * float(wrench[0])
    radius = _effective_radius(contact.cop_xy, polygon)
    limit = mu * contact.fz_n * radius
    if not (math.isfinite(free) and math.isfinite(limit)):
        raise GRFContractError(f"free moment {free} N*m and limit {limit} N*m must be finite")
    margin = limit - abs(free)
    if margin < -tol:
        raise FreeMomentError(
            f"free moment {free} N*m exceeds the friction bound mu*Fz*rho = {limit} N*m "
            f"(margin {margin} N*m, tol_nm {tol} N*m)"
        )
    used = abs(free) / limit if limit > 0.0 else 0.0
    return FreeMomentResult(free, radius, limit, margin, used)


def _settings(polygon_xy: object, mu: object, tol_nm: object) -> tuple[FloatArray, float, float]:
    """Validate the polygon and scalars once for both entry points."""
    return (
        _validated_polygon_ccw(polygon_xy),
        _bounded_real_scalar(mu, "mu", positive=True, upper=MAX_MU),
        _bounded_real_scalar(tol_nm, "tol_nm", positive=False, upper=MAX_TOL_NM),
    )


def check_free_moment(
    wrench: object, polygon_xy: object, mu: float, *, tol_nm: float = 0.0
) -> FreeMomentResult:
    """Verify ``|Mz_free| <= mu * Fz * rho(cop) + tol_nm`` for one ground wrench.

    Preconditions: a finite numeric 6-wrench at the ground plane, a convex support
    polygon in the same frame, ``0 < mu <= MAX_MU`` and ``0 <= tol_nm <= MAX_TOL_NM``.
    An unloaded foot or a centre of pressure outside the polygon raises first.
    Postconditions: ``margin_nm >= -tol_nm`` and every result field is finite.
    """
    polygon, friction, tol = _settings(polygon_xy, mu, tol_nm)
    row = _as_float64(wrench, "wrench")
    if row.shape != (_WRENCH_DIM,):
        raise GRFContractError(f"wrench must have shape ({_WRENCH_DIM},), got {row.shape}")
    return _check_row(row, polygon, friction, tol)


def check_free_moment_trajectory(
    wrenches: object, polygon_xy: object, mu: float, *, tol_nm: float = 0.0
) -> list[FreeMomentResult]:
    """Check every row of a ``(T, 6)`` wrench series in order; fail on the first breach."""
    polygon, friction, tol = _settings(polygon_xy, mu, tol_nm)
    series = _as_float64(wrenches, "wrenches")
    if series.ndim != 2 or series.shape[1] != _WRENCH_DIM or series.shape[0] < 1:
        raise GRFContractError(
            f"wrenches must have shape (T, {_WRENCH_DIM}) with T >= 1, got {series.shape}"
        )
    results: list[FreeMomentResult] = []
    for frame, row in enumerate(series):
        try:
            results.append(_check_row(row, polygon, friction, tol))
        except GRFContractError as err:
            raise type(err)(f"frame {frame}: {err}") from err
    return results
