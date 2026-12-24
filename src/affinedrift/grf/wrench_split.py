"""Double-support wrench-split closure for the GRF gate (#5968).

Both foot wrenches are taken about one world point, so the ground wrench equals
their sum exactly. A reported split that does not add up, or that loads a foot
negatively (unilateral contact), is not a physical decomposition. Closure fixes
the sum only: the *split* itself stays the article's indeterminate loop family.

SI units: forces in N, moments in N*m; ``w = [Fx, Fy, Fz, Mx, My, Mz]``. Guards
are ``if ...: raise`` (never ``assert``), so ``python -O`` cannot elide them.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from .cop_bounds import GRFContractError, VerticalGRFPositivityError, _holds_text

__all__ = [
    "DEFAULT_CLOSURE_ATOL",
    "DEFAULT_MIN_TOTAL_FZ_N",
    "MAX_CLOSURE_ATOL",
    "WrenchSplit",
    "check_wrench_split",
]

DEFAULT_CLOSURE_ATOL = 1e-9
DEFAULT_MIN_TOTAL_FZ_N = 1e-6
# ``atol`` absorbs plate resolution and round-off, never an unclosed split: above
# 1 (mixed N and N*m) the sum is no longer checked and the Fz fractions need not
# add to one.
MAX_CLOSURE_ATOL = 1.0
_WRENCH_DIM = 6
_FZ_INDEX = 2


@dataclass(frozen=True)
class WrenchSplit:
    """A closed two-foot split: residual of the sum and each foot's share of Fz."""

    residual_norm: float
    left_fz_fraction: float
    right_fz_fraction: float


def _is_bool(value: object) -> bool:
    """True for a bool scalar or any array/sequence holding bool data."""
    if isinstance(value, bool | np.bool_):
        return True
    try:
        raw = np.asarray(value)
    except (TypeError, ValueError):
        return False
    return raw.dtype.kind == "b" or (
        raw.dtype.kind == "O" and any(isinstance(x, bool | np.bool_) for x in raw.flat)
    )


def _wrench(value: object, name: str) -> NDArray[np.float64]:
    """Return ``value`` as a finite float64 6-vector, never from boolean data."""
    if _is_bool(value):
        raise GRFContractError(f"{name} must be numeric, not boolean")
    if _holds_text(value):
        raise GRFContractError(f"{name} must be numeric, not text")
    try:
        arr = np.array(value, dtype=np.float64, copy=True)
    except (TypeError, ValueError, OverflowError) as err:
        raise GRFContractError(f"{name} must be a numeric array: {err}") from err
    if arr.shape != (_WRENCH_DIM,):
        raise GRFContractError(f"{name} must have shape ({_WRENCH_DIM},), got {arr.shape}")
    if not np.all(np.isfinite(arr)):
        raise GRFContractError(f"{name} must have all finite entries")
    return arr


def _scalar(value: object, name: str, *, positive: bool, upper: float | None = None) -> float:
    """Return a finite non-bool real; ``> 0`` when ``positive`` else ``>= 0``; ``<= upper``."""
    if _is_bool(value) or not isinstance(value, int | float | np.integer | np.floating):
        raise GRFContractError(f"{name} must be a real number, got {value!r}")
    number = float(value)
    if not math.isfinite(number) or number < 0.0 or (positive and number == 0.0):
        bound = "> 0" if positive else ">= 0"
        raise GRFContractError(f"{name} must be finite and {bound}, got {value!r}")
    if upper is not None and number > upper:
        raise GRFContractError(f"{name} must be <= {upper}, got {value!r}")
    return number


def check_wrench_split(
    total: object,
    left: object,
    right: object,
    *,
    atol: float = DEFAULT_CLOSURE_ATOL,
    min_fz_n: float = DEFAULT_MIN_TOTAL_FZ_N,
) -> WrenchSplit:
    """Verify ``total == left + right`` and unilateral contact; return the split.

    Preconditions: three finite numeric 6-wrenches about the same point,
    ``0 <= atol <= MAX_CLOSURE_ATOL`` and ``min_fz_n > 0`` (bool and text
    rejected). Postconditions: the residual norm of
    ``total - left - right`` is at most ``atol``; the total
    vertical force is at least ``min_fz_n``; neither foot pulls (``Fz >= 0``);
    the two Fz fractions are non-negative and sum to one.
    """
    tolerance = _scalar(atol, "atol", positive=False, upper=MAX_CLOSURE_ATOL)
    min_fz = _scalar(min_fz_n, "min_fz_n", positive=True)
    w_total, w_left, w_right = (
        _wrench(total, "total"),
        _wrench(left, "left"),
        _wrench(right, "right"),
    )
    total_fz = float(w_total[_FZ_INDEX])
    if total_fz < min_fz:
        raise VerticalGRFPositivityError(
            f"total Fz must be >= min_fz_n ({min_fz} N), got {total_fz} N"
        )
    for name, wrench in (("left", w_left), ("right", w_right)):
        if wrench[_FZ_INDEX] < 0.0:
            raise VerticalGRFPositivityError(
                f"{name} foot Fz must be >= 0 for unilateral contact, got {wrench[_FZ_INDEX]} N"
            )
    residual = float(np.linalg.norm(w_total - w_left - w_right))
    if residual > tolerance:
        raise GRFContractError(
            f"wrench split closure residual {residual:.3e} exceeds atol {tolerance:.3e}"
        )
    return WrenchSplit(
        residual_norm=residual,
        left_fz_fraction=float(w_left[_FZ_INDEX]) / total_fz,
        right_fz_fraction=float(w_right[_FZ_INDEX]) / total_fz,
    )
