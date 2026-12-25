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

from .cop_bounds import (
    GRFContractError,
    VerticalGRFPositivityError,
    _as_float64,
    _bounded_real_scalar,
)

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


def _wrench(value: object, name: str) -> NDArray[np.float64]:
    """Return ``value`` as a finite float64 6-vector, rejecting bool and text."""
    arr = _as_float64(value, name)
    if arr.shape != (_WRENCH_DIM,):
        raise GRFContractError(f"{name} must have shape ({_WRENCH_DIM},), got {arr.shape}")
    return arr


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
    rejected). Postconditions: the residual norm of ``total - left - right`` is
    finite and at most ``atol``; the total vertical force is at least
    ``min_fz_n``; neither foot pulls (``Fz >= 0``); both Fz fractions are
    finite, non-negative, and sum to one within closure tolerance.
    """
    tolerance = _bounded_real_scalar(atol, "atol", positive=False, upper=MAX_CLOSURE_ATOL)
    min_fz = _bounded_real_scalar(min_fz_n, "min_fz_n", positive=True)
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
    with np.errstate(over="ignore", invalid="ignore"):
        residual = float(np.linalg.norm(w_total - w_left - w_right))
    if not math.isfinite(residual) or residual > tolerance:
        raise GRFContractError(
            f"wrench split closure residual {residual:.3e} exceeds atol {tolerance:.3e}"
        )
    left_fraction = float(w_left[_FZ_INDEX]) / total_fz
    right_fraction = float(w_right[_FZ_INDEX]) / total_fz
    if not (math.isfinite(left_fraction) and math.isfinite(right_fraction)):
        raise GRFContractError(
            f"wrench split Fz fractions must be finite, got ({left_fraction!r}, {right_fraction!r})"
        )
    return WrenchSplit(
        residual_norm=residual,
        left_fz_fraction=left_fraction,
        right_fz_fraction=right_fraction,
    )
