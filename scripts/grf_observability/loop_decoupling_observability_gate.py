"""Pelvis-rooted upper/lower closed-loop decoupling and conditioning gate (#5968).

Pure-NumPy float64 verification of ``v = [v_fb; v_L; v_U]``: structural
floating-base decoupling (``B_fb = 0``, ``J_grip,fb = 0``), floating-base
closure, invariance of the minimum-norm net-GRF reconstruction to any finite
bilateral hand-grip wrench, and SVD conditioning of the dual-plate GRF block
and the upper-limb grip block.

Every guard raises through ``_require`` (never a bare ``assert``), so
enforcement is identical under ``python -O``; the module does no I/O, prints
nothing, and mutates no caller input.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

_N_FB = 6


class LoopDecouplingGateError(ValueError):
    """Precondition, postcondition, or domain-hygiene failure in decoupling gate."""


class BlockDecouplingViolationError(LoopDecouplingGateError):
    """Floating-base block-decoupling, closure, or wrench-residual violation."""


class MatrixConditioningError(LoopDecouplingGateError):
    """Rank-deficiency or excessive condition-number failure."""


def _require(
    cond: bool,
    message: str,
    exc: type[LoopDecouplingGateError] = LoopDecouplingGateError,
) -> None:
    if not cond:
        raise exc(message)


def _as_int(value: object, name: str) -> int:
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)):
        raise LoopDecouplingGateError(f"{name} must be an integer, got {type(value).__name__}")
    return int(value)


def _as_float(value: object, name: str) -> float:
    if isinstance(value, (bool, np.bool_, complex, np.complexfloating)):
        raise LoopDecouplingGateError(f"{name} must be a real scalar, got {type(value).__name__}")
    if not isinstance(value, (int, float, np.integer, np.floating)):
        raise LoopDecouplingGateError(f"{name} must be a real scalar, got {type(value).__name__}")
    try:
        out = float(value)
    except (OverflowError, ValueError, TypeError) as exc:
        raise LoopDecouplingGateError(f"{name} must be finite, got {value!r}") from exc
    if not math.isfinite(out):
        raise LoopDecouplingGateError(f"{name} must be finite, got {out!r}")
    return out


def _as_array(
    value: object,
    name: str,
    *,
    ndim: int,
    rows: int | None = None,
    min_rows: int | None = None,
    cols: int | None = None,
) -> NDArray[np.float64]:
    if isinstance(value, (str, bytes)) or value is None:
        raise LoopDecouplingGateError(f"{name} must be a rectangular numeric array")
    try:
        arr = np.asarray(value)
    except (TypeError, ValueError) as exc:
        raise LoopDecouplingGateError(f"{name} must be a rectangular numeric array: {exc}") from exc
    _require(arr.ndim == ndim, f"{name} must be {ndim}-D, got {arr.ndim}-D")
    if np.issubdtype(arr.dtype, np.bool_) or np.issubdtype(arr.dtype, np.complexfloating):
        raise LoopDecouplingGateError(f"{name} must be real, got dtype {arr.dtype}")
    if arr.dtype == object:
        flat = [_as_float(el, f"{name}[]") for el in arr.ravel()]
        out = np.array(flat, dtype=np.float64).reshape(arr.shape)
    elif np.issubdtype(arr.dtype, np.integer) or np.issubdtype(arr.dtype, np.floating):
        out = np.array(arr, dtype=np.float64, copy=True)
    else:
        raise LoopDecouplingGateError(f"{name} has unsupported dtype {arr.dtype}")
    if rows is not None:
        _require(out.shape[0] == rows, f"{name} needs {rows} rows, got {out.shape[0]}")
    if min_rows is not None:
        _require(out.shape[0] >= min_rows, f"{name} needs >= {min_rows} rows")
    if cols is not None:
        _require(out.shape[1] == cols, f"{name} needs {cols} columns, got {out.shape[1]}")
    _require(bool(np.all(np.isfinite(out))), f"{name} must be finite")
    return out


def _freeze(arr: NDArray[np.float64]) -> NDArray[np.float64]:
    out = np.array(arr, dtype=np.float64, copy=True)
    out.setflags(write=False)
    return out


def _max_abs(arr: NDArray[np.float64]) -> float:
    return float(np.max(np.abs(arr))) if arr.size else 0.0


@dataclass(frozen=True)
class VelocityPartition:
    """Pelvis-rooted velocity partition sizes ``(n_fb, n_lower, n_upper)``."""

    n_fb: int
    n_lower: int
    n_upper: int

    def __post_init__(self) -> None:
        n_fb = _as_int(self.n_fb, "n_fb")
        n_lower = _as_int(self.n_lower, "n_lower")
        n_upper = _as_int(self.n_upper, "n_upper")
        _require(n_fb == _N_FB, f"n_fb must be {_N_FB}, got {n_fb}")
        _require(n_lower >= 1, f"n_lower must be >= 1, got {n_lower}")
        _require(n_upper >= 1, f"n_upper must be >= 1, got {n_upper}")
        object.__setattr__(self, "n_fb", n_fb)
        object.__setattr__(self, "n_lower", n_lower)
        object.__setattr__(self, "n_upper", n_upper)

    @property
    def n_v(self) -> int:
        """Total generalized velocity dimension."""
        return self.n_fb + self.n_lower + self.n_upper

    @property
    def upper_slice(self) -> slice:
        """Column slice selecting the upper-limb velocity block."""
        return slice(self.n_fb + self.n_lower, self.n_v)


@dataclass(frozen=True)
class ConditioningReport:
    """Immutable SVD rank and 2-norm condition-number report of one Jacobian block."""

    rank: int
    expected_rank: int
    sigma_min: float
    sigma_max: float
    cond: float
    max_cond: float
    passed: bool

    def __post_init__(self) -> None:
        for name in ("rank", "expected_rank"):
            object.__setattr__(self, name, _as_int(getattr(self, name), name))
        for name in ("sigma_min", "sigma_max", "cond", "max_cond"):
            object.__setattr__(self, name, _as_float(getattr(self, name), name))
        _require(isinstance(self.passed, (bool, np.bool_)), "passed must be a bool")
        object.__setattr__(self, "passed", bool(self.passed))


@dataclass(frozen=True)
class LoopDecouplingGateReport:
    """Frozen verdict of the pelvis-rooted floating-base loop-decoupling gate."""

    n_v: int
    b_fb_max_abs: float
    j_grip_fb_max_abs: float
    fb_residual_inf: float
    grf_leak_inf: float
    grf_min_norm: NDArray[np.float64]
    grf_conditioning: ConditioningReport
    grip_conditioning: ConditioningReport
    decoupled: bool

    def __post_init__(self) -> None:
        object.__setattr__(self, "n_v", _as_int(self.n_v, "n_v"))
        for name in ("b_fb_max_abs", "j_grip_fb_max_abs", "fb_residual_inf", "grf_leak_inf"):
            object.__setattr__(self, name, _as_float(getattr(self, name), name))
        for name in ("grf_conditioning", "grip_conditioning"):
            _require(isinstance(getattr(self, name), ConditioningReport), f"bad {name}")
        _require(isinstance(self.decoupled, (bool, np.bool_)), "decoupled must be a bool")
        object.__setattr__(self, "decoupled", bool(self.decoupled))
        frozen = _freeze(_as_array(self.grf_min_norm, "grf_min_norm", ndim=1))
        object.__setattr__(self, "grf_min_norm", frozen)


def check_matrix_conditioning(
    mat: object,
    *,
    expected_rank: int,
    max_cond: float = 1e8,
    rcond: float = 1e-12,
    name: str = "matrix",
) -> ConditioningReport:
    """Compute SVD singular values in float64 and enforce rank and condition-number bounds."""
    rank_expected = _as_int(expected_rank, "expected_rank")
    _require(rank_expected >= 1, f"expected_rank must be >= 1, got {rank_expected}")
    max_cond_f = _as_float(max_cond, "max_cond")
    _require(max_cond_f >= 1.0, f"max_cond must be >= 1.0, got {max_cond_f}")
    rcond_f = _as_float(rcond, "rcond")
    _require(0.0 < rcond_f < 1.0, f"rcond must satisfy 0.0 < rcond < 1.0, got {rcond_f}")
    _require(isinstance(name, str) and name != "", "name must be a non-empty string")

    arr = _as_array(mat, name, ndim=2, min_rows=1)
    _require(arr.shape[1] >= 1, f"{name} must have at least one column")
    _require(
        rank_expected <= min(arr.shape),
        f"expected_rank {rank_expected} out of bounds for shape {arr.shape}",
    )

    sigma = np.sort(np.asarray(np.linalg.svd(arr, compute_uv=False), dtype=np.float64))[::-1]
    sigma_max = float(sigma[0])
    _require(
        sigma_max > 0.0,
        f"{name} is rank-deficient: all singular values are zero (rank 0 != {rank_expected})",
        MatrixConditioningError,
    )
    rank = int(np.count_nonzero(sigma > rcond_f * sigma_max))
    _require(
        rank == rank_expected,
        f"{name} numerical rank {rank} != expected rank {rank_expected}",
        MatrixConditioningError,
    )
    sigma_min = float(sigma[rank_expected - 1])
    _require(sigma_min > 0.0, f"{name}: sigma_min must be positive", MatrixConditioningError)
    cond = sigma_max / sigma_min
    _require(
        math.isfinite(cond) and cond <= max_cond_f,
        f"{name} is ill-conditioned: cond {cond:.3e} > max_cond {max_cond_f:.3e}",
        MatrixConditioningError,
    )
    return ConditioningReport(
        rank=rank,
        expected_rank=rank_expected,
        sigma_min=sigma_min,
        sigma_max=sigma_max,
        cond=cond,
        max_cond=max_cond_f,
        passed=True,
    )


def verify_loop_decoupling_observability_gate(
    M_fb: object,
    h_fb: object,
    dv: object,
    B: object,
    u: object,
    J_grf_fb: object,
    lambda_grf: object,
    J_grip: object,
    lambda_grip: object,
    partition: VelocityPartition,
    *,
    max_grf_cond: float = 1e8,
    max_grip_cond: float = 1e8,
    rcond: float = 1e-12,
    zero_tol: float = 1e-12,
    residual_tol: float = 1e-11,
) -> LoopDecouplingGateReport:
    """Verify floating-base decoupling, GRF closure, and Jacobian conditioning.

    Invariants: the floating-base actuation and grip-coupling blocks vanish
    within ``zero_tol``; the closure residual and the internal-grip GRF
    reconstruction leak stay within ``residual_tol``; ``J_grf,fb^T`` has rank
    ``n_fb`` and the upper-limb block ``J_grip,U`` has full row rank, each
    within its condition-number budget.
    """
    limits = {
        "max_grf_cond": _as_float(max_grf_cond, "max_grf_cond"),
        "max_grip_cond": _as_float(max_grip_cond, "max_grip_cond"),
        "rcond": _as_float(rcond, "rcond"),
        "zero_tol": _as_float(zero_tol, "zero_tol"),
        "residual_tol": _as_float(residual_tol, "residual_tol"),
    }
    for lim_name in ("max_grf_cond", "max_grip_cond"):
        _require(limits[lim_name] >= 1.0, f"{lim_name} must be >= 1.0, got {limits[lim_name]}")
    for lim_name in ("zero_tol", "residual_tol"):
        _require(limits[lim_name] >= 0.0, f"{lim_name} must be >= 0.0, got {limits[lim_name]}")
    rcond_f = limits["rcond"]
    _require(0.0 < rcond_f < 1.0, f"rcond must satisfy 0.0 < rcond < 1.0, got {rcond_f}")
    _require(isinstance(partition, VelocityPartition), "partition must be a VelocityPartition")

    n_v = partition.n_v
    mat_m_fb = _as_array(M_fb, "M_fb", ndim=2, rows=_N_FB, cols=n_v)
    vec_h_fb = _as_array(h_fb, "h_fb", ndim=1, rows=_N_FB)
    vec_dv = _as_array(dv, "dv", ndim=1, rows=n_v)
    mat_b = _as_array(B, "B", ndim=2, rows=n_v)
    n_u = int(mat_b.shape[1])
    _require(n_u >= 1, f"B must have at least one column, got {n_u}")
    vec_u = _as_array(u, "u", ndim=1, rows=n_u)
    mat_j_grf = _as_array(J_grf_fb, "J_grf_fb", ndim=2, min_rows=_N_FB, cols=_N_FB)
    vec_lambda_grf = _as_array(lambda_grf, "lambda_grf", ndim=1, rows=int(mat_j_grf.shape[0]))
    mat_j_grip = _as_array(J_grip, "J_grip", ndim=2, min_rows=1, cols=n_v)
    m_grip = int(mat_j_grip.shape[0])
    max_rows = partition.n_upper
    _require(1 <= m_grip <= max_rows, f"J_grip needs 1..{max_rows} rows, got {m_grip}")
    vec_lambda_grip = _as_array(lambda_grip, "lambda_grip", ndim=1, rows=m_grip)

    b_fb = mat_b[:_N_FB, :]
    j_grip_fb = mat_j_grip[:, :_N_FB]
    b_fb_max_abs = _max_abs(b_fb)
    j_grip_fb_max_abs = _max_abs(j_grip_fb)
    zero_tol_f = limits["zero_tol"]
    _require(
        b_fb_max_abs <= zero_tol_f,
        f"B_fb must be zero within {zero_tol_f:.3e}, got {b_fb_max_abs:.3e}",
        BlockDecouplingViolationError,
    )
    _require(
        j_grip_fb_max_abs <= zero_tol_f,
        f"J_grip,fb must be zero within {zero_tol_f:.3e}, got {j_grip_fb_max_abs:.3e}",
        BlockDecouplingViolationError,
    )

    grf_conditioning = check_matrix_conditioning(
        mat_j_grf.T,
        expected_rank=_N_FB,
        max_cond=limits["max_grf_cond"],
        rcond=rcond_f,
        name="J_grf_fb^T",
    )
    grip_conditioning = check_matrix_conditioning(
        mat_j_grip[:, partition.upper_slice],
        expected_rank=m_grip,
        max_cond=limits["max_grip_cond"],
        rcond=rcond_f,
        name="J_grip_U",
    )

    residual_tol_f = limits["residual_tol"]
    w_fb = mat_m_fb @ vec_dv + vec_h_fb
    grip_to_base = j_grip_fb.T @ vec_lambda_grip
    residual = w_fb - b_fb @ vec_u - mat_j_grf.T @ vec_lambda_grf - grip_to_base
    fb_residual_inf = _max_abs(residual)
    _require(
        fb_residual_inf <= residual_tol_f,
        f"floating-base wrench residual {fb_residual_inf:.3e} > residual_tol {residual_tol_f:.3e}",
        BlockDecouplingViolationError,
    )

    pinv_grf = np.linalg.pinv(mat_j_grf.T, rcond=rcond_f)
    free_wrench = w_fb - b_fb @ vec_u
    grf_min_norm = pinv_grf @ (free_wrench - grip_to_base)
    grf_leak_inf = _max_abs(grf_min_norm - pinv_grf @ free_wrench)
    _require(
        grf_leak_inf <= residual_tol_f,
        f"GRF grip leak {grf_leak_inf:.3e} > residual_tol {residual_tol_f:.3e}",
        BlockDecouplingViolationError,
    )

    return LoopDecouplingGateReport(
        n_v=n_v,
        b_fb_max_abs=b_fb_max_abs,
        j_grip_fb_max_abs=j_grip_fb_max_abs,
        fb_residual_inf=fb_residual_inf,
        grf_leak_inf=grf_leak_inf,
        grf_min_norm=grf_min_norm,
        grf_conditioning=grf_conditioning,
        grip_conditioning=grip_conditioning,
        decoupled=True,
    )
