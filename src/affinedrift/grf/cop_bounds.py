"""GRF positivity and center-of-pressure support-polygon contracts.

SI units throughout: forces in N, moments in N*m, coordinates in m.
Frame: right-handed, Z up, ground plane z = 0, so for wrench
w = [Fx, Fy, Fz, Mx, My, Mz] the CoP is (-My/Fz, Mx/Fz).
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from typing import Any, cast

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]

# ``tol_m`` is numerical slack for a CoP on the polygon edge, never a physical
# relaxation: above 1 mm a tolerance could admit any CoP and switch the gate off.
MAX_TOL_M = 1e-3
_MIN_AREA_M2 = 1e-12
_CROSS_TOL = 1e-15
# Same-sign turns sum to a whole number of revolutions; a simple polygon makes exactly one.
_TURN_TOL = 1e-6


class GRFContractError(ValueError):
    """Base class for GRF/CoP contract violations."""


class VerticalGRFPositivityError(GRFContractError):
    """Raised when Fz is below the strictly positive minimum ``min_fz_n``."""


class SupportPolygonBoundsError(GRFContractError):
    """Raised when the CoP lies outside the support polygon beyond tolerance."""


class InvalidSupportPolygonError(GRFContractError):
    """Raised for non-finite, degenerate, or non-convex support polygons."""


@dataclass(frozen=True, eq=False)
class CoPCheckResult:
    """Result of a passing CoP containment check."""

    cop_xy: FloatArray
    fz_n: float
    margin_m: float


def _array_holds_bool(value: NDArray[Any], _seen: frozenset[int]) -> bool:
    """True if an ndarray is bool-typed or an object array holding bool data."""
    if value.dtype.kind == "b":
        return True
    if value.dtype.kind != "O":
        return False
    # np.asarray wraps an opaque scalar (dict, set, generator) in a 0-d object
    # array holding the value itself; do not follow that self-wrap.
    return any(item is not value and _holds_bool(item, _seen) for item in value.flat)


def _mapping_holds_bool(value: Mapping[object, object], _seen: frozenset[int]) -> bool:
    """True if a mapping key or value holds bool data, bounded against cycles."""
    if id(value) in _seen:
        return False
    seen = _seen | {id(value)}
    return any(_holds_bool(key, seen) or _holds_bool(item, seen) for key, item in value.items())


def _iterator_holds_bool(value: object, iterator: Iterator[object], _seen: frozenset[int]) -> bool:
    """True if a re-iterable container holds bool data, bounded against cycles.

    One-shot iterators are not walked: numpy cannot coerce them to a float
    array anyway, and walking would consume them or hang on infinite ones.
    """
    if iterator is value or id(value) in _seen:
        return False
    seen = _seen | {id(value)}
    return any(_holds_bool(item, seen) for item in iterator)


def _holds_bool(value: object, _seen: frozenset[int] = frozenset()) -> bool:
    """True if ``value`` is a bool scalar or an array/container holding bool data.

    Containers are walked element by element before any coercion:
    ``np.asarray([True, 0.5])`` upcasts to float64 and would hide the bool.
    The walk covers every re-iterable container numpy can coerce (lists,
    tuples, deques, UserList, sequence-protocol objects), not just list/tuple.
    """
    if isinstance(value, bool | np.bool_):
        return True
    if isinstance(value, np.ndarray):
        return _array_holds_bool(value, _seen)
    if isinstance(value, str | bytes | bytearray):
        return False
    if isinstance(value, Mapping):
        return _mapping_holds_bool(value, _seen)
    # Any other container numpy can coerce may be iterable directly or via
    # the sequence protocol (__len__/__getitem__ without __iter__), which
    # isinstance(..., Iterable) does not detect; iter() covers both.
    try:
        # cast: iter() accepts sequence-protocol objects at runtime that the
        # Iterable overload excludes; non-iterables raise TypeError below.
        iterator = iter(cast(Iterable[object], value))
    except (TypeError, ValueError):
        iterator = None
    if iterator is not None:
        return _iterator_holds_bool(value, iterator, _seen)
    try:
        raw = np.asarray(value)
    except (TypeError, ValueError):
        return False
    if raw.dtype.kind == "O" and raw.ndim == 0:
        # A non-iterable opaque scalar (None, object()) wraps itself; it is not
        # a bool (checked above), and following the wrap would recurse forever.
        return False
    return _array_holds_bool(raw, _seen)


def _holds_text(value: object) -> bool:
    """True if ``value`` is, or numpy would read it as, str/bytes data.

    ``np.array(["1", "2"], dtype=float64)`` parses the strings, and a
    ``bytearray`` coerces through the buffer protocol to its byte values.
    """
    if isinstance(value, str | bytes | bytearray | memoryview):
        return True
    try:
        raw = np.asarray(value)
    except (TypeError, ValueError):
        return False  # ragged or opaque: the float64 coercion reports it
    if raw.dtype.kind in "SU":
        return True
    return raw.dtype.kind == "O" and any(
        isinstance(item, str | bytes | bytearray) for item in raw.flat
    )


def _as_float64(
    value: object, name: str, exc: type[GRFContractError] = GRFContractError
) -> FloatArray:
    """Coerce ``value`` to a finite float64 array or raise ``exc``.

    Boolean data is rejected: numpy would read ``True`` as 1.0 metre or newton.
    Text data is rejected: numpy would parse ``"100"`` as a measured 100.0.
    """
    if _holds_bool(value):
        raise exc(f"{name} must be numeric, not boolean")
    if _holds_text(value):
        raise exc(f"{name} must be numeric, not text")
    try:
        arr = np.array(value, dtype=np.float64, copy=True)
    except (TypeError, ValueError, OverflowError) as err:
        raise exc(f"{name} must be a numeric array: {err}") from err
    if not np.all(np.isfinite(arr)):
        raise exc(f"{name} must have all finite entries")
    return arr


def _real_scalar(name: str, value: object) -> float:
    """Return ``value`` as a float, requiring a non-bool real scalar (no text)."""
    if _holds_bool(value):
        raise GRFContractError(f"{name} must be numeric, not boolean, got {value!r}")
    if not isinstance(value, int | float | np.integer | np.floating):
        raise GRFContractError(f"{name} must be a real number, got {value!r}")
    try:
        return float(value)
    except OverflowError as err:
        raise GRFContractError(f"{name} must be finite, got {value!r}") from err


def _bounded_real_scalar(
    value: object,
    name: str,
    *,
    positive: bool,
    upper: float | None = None,
) -> float:
    """Return a finite non-bool real; ``> 0`` when ``positive`` else ``>= 0``; ``<= upper``."""
    val = _real_scalar(name, value)
    if not np.isfinite(val) or val < 0.0 or (positive and val == 0.0):
        bound = "> 0" if positive else ">= 0"
        raise GRFContractError(f"{name} must be finite and {bound}, got {value!r}")
    if upper is not None and val > upper:
        raise GRFContractError(f"{name} must be <= {upper}, got {value!r}")
    return val


def _validate_positive(name: str, value: float) -> float:
    """Return ``value`` as a float, requiring it to be finite and > 0."""
    return _bounded_real_scalar(value, name, positive=True)


def _polygon_metrics(poly: FloatArray) -> tuple[float, FloatArray, float]:
    """Compute twice-area, vertex cross products, and winding turns; reject float64 overflow."""
    with np.errstate(over="ignore", invalid="ignore"):
        edges = np.roll(poly, -1, axis=0) - poly
        if not np.all(np.isfinite(edges)):
            raise InvalidSupportPolygonError("polygon edges overflow float64")
        if np.any(np.all(edges == 0.0, axis=1)):
            raise InvalidSupportPolygonError("polygon has duplicate consecutive vertices")
        twice_area = float(
            np.sum(poly[:, 0] * np.roll(poly[:, 1], -1) - np.roll(poly[:, 0], -1) * poly[:, 1])
        )
        next_edges = np.roll(edges, -1, axis=0)
        crosses = edges[:, 0] * next_edges[:, 1] - edges[:, 1] * next_edges[:, 0]
        dots = np.sum(edges * next_edges, axis=1)
    if (
        not np.isfinite(twice_area)
        or not np.all(np.isfinite(crosses))
        or not np.all(np.isfinite(dots))
    ):
        raise InvalidSupportPolygonError("polygon geometry overflows float64")
    turns = abs(float(np.sum(np.arctan2(crosses, dots)))) / (2.0 * np.pi)
    if not np.isfinite(turns):
        raise InvalidSupportPolygonError("polygon winding number is non-finite")
    return twice_area, crosses, turns


def _validated_polygon_ccw(polygon_xy: object) -> FloatArray:
    """Validate a convex support polygon and return its vertices counter-clockwise."""
    poly = _as_float64(polygon_xy, "polygon_xy", InvalidSupportPolygonError)
    if poly.ndim != 2 or poly.shape[1] != 2 or poly.shape[0] < 3:
        raise InvalidSupportPolygonError(
            f"polygon_xy must have shape (N, 2) with N >= 3, got {poly.shape}"
        )
    twice_area, crosses, turns = _polygon_metrics(poly)
    if abs(twice_area) / 2.0 <= _MIN_AREA_M2:
        raise InvalidSupportPolygonError("polygon area is zero or near zero (collinear/degenerate)")
    if np.any(np.abs(crosses) <= _CROSS_TOL):
        raise InvalidSupportPolygonError("polygon is collinear/degenerate at a vertex")
    if np.any(crosses > 0.0) and np.any(crosses < 0.0):
        raise InvalidSupportPolygonError("polygon is not convex")
    if abs(turns - 1.0) > _TURN_TOL:
        raise InvalidSupportPolygonError(
            f"polygon winds around itself {turns:.3g} times; it must be simple (one turn)"
        )
    return poly[::-1].copy() if twice_area < 0.0 else poly


def compute_cop(wrench: FloatArray, *, min_fz_n: float = 1e-6) -> FloatArray:
    """Project a 6D ground wrench onto the z=0 plane under Fz positivity.

    Raises VerticalGRFPositivityError if Fz < min_fz_n (incl. adhesive Fz < 0).
    """
    min_fz = _validate_positive("min_fz_n", min_fz_n)
    w = _as_float64(wrench, "wrench")
    if w.shape != (6,):
        raise GRFContractError(f"wrench must have shape (6,), got {w.shape}")
    fz = float(w[2])
    if fz < min_fz:
        raise VerticalGRFPositivityError(
            f"Fz must be >= min_fz_n ({min_fz} N) for unilateral contact, got {fz} N"
        )
    cop = np.array([-w[4] / fz, w[3] / fz], dtype=np.float64)
    if not np.all(np.isfinite(cop)):
        raise GRFContractError("computed CoP is non-finite")
    return cop


def signed_distance_to_convex_polygon(point_xy: FloatArray, polygon_xy: FloatArray) -> float:
    """Signed metric distance (m) to a strictly convex polygon; >0 inside."""
    pt = _as_float64(point_xy, "point_xy")
    if pt.shape != (2,):
        raise GRFContractError(f"point_xy must have shape (2,), got {pt.shape}")
    poly = _validated_polygon_ccw(polygon_xy)
    edges = np.roll(poly, -1, axis=0) - poly
    rel = pt - poly
    crosses = edges[:, 0] * rel[:, 1] - edges[:, 1] * rel[:, 0]
    dist = float(np.min(crosses / np.linalg.norm(edges, axis=1)))
    if not np.isfinite(dist):
        raise GRFContractError("signed distance is non-finite")
    return dist


def assert_cop_in_support_polygon(
    wrench: FloatArray,
    polygon_xy: FloatArray,
    *,
    min_fz_n: float = 1e-6,
    tol_m: float = 1e-9,
) -> CoPCheckResult:
    """Assert CoP(wrench) is inside polygon_xy within tol_m; return the check.

    ``tol_m`` is edge slack in ``[0, MAX_TOL_M]``; a larger value is refused.
    """
    tol = _bounded_real_scalar(tol_m, "tol_m", positive=False, upper=MAX_TOL_M)
    cop = compute_cop(wrench, min_fz_n=min_fz_n)
    margin = signed_distance_to_convex_polygon(cop, polygon_xy)
    if margin < -tol:
        raise SupportPolygonBoundsError(
            f"CoP {cop.tolist()} margin {margin} m is below -tol_m ({tol} m)"
        )
    return CoPCheckResult(
        cop_xy=cop, fz_n=float(np.asarray(wrench, dtype=np.float64)[2]), margin_m=margin
    )


def assert_grf_trajectory_valid(
    wrenches: FloatArray,
    polygon_xy: FloatArray,
    *,
    min_fz_n: float = 1e-6,
    tol_m: float = 1e-9,
) -> list[CoPCheckResult]:
    """Validate every (T, 6) wrench in order; fail closed on first violation."""
    traj = _as_float64(wrenches, "wrenches")
    if traj.ndim != 2 or traj.shape[1] != 6 or traj.shape[0] < 1:
        raise GRFContractError(f"wrenches must have shape (T, 6) with T >= 1, got {traj.shape}")
    _validated_polygon_ccw(polygon_xy)
    results: list[CoPCheckResult] = []
    for t in range(traj.shape[0]):
        try:
            results.append(
                assert_cop_in_support_polygon(traj[t], polygon_xy, min_fz_n=min_fz_n, tol_m=tol_m)
            )
        except GRFContractError as err:
            raise type(err)(f"frame {t}: {err}") from err
    return results
