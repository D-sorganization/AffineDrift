"""Pelvis-rooted upper/lower closed-loop decoupling and GRF observability gate."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray


class LoopDecouplingGateError(ValueError):
    """Precondition, postcondition, or domain-hygiene failure in decoupling gate."""


class BlockDecouplingViolationError(LoopDecouplingGateError):
    """Floating-base block-decoupling or wrench-residual invariant violation."""


class MatrixConditioningError(LoopDecouplingGateError):
    """Rank-deficiency or excessive condition-number failure."""


def _require(condition: bool, exc_cls: type[LoopDecouplingGateError], message: str) -> None:
    if not condition:
        raise exc_cls(message)


def _as_strict_int(value: object, name: str) -> int:
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)):
        raise LoopDecouplingGateError(f"{name} must be an int, got {type(value).__name__}")
    return int(value)


def _as_f64_scalar(value: object, name: str) -> float:
    if isinstance(value, (bool, np.bool_, complex, np.complexfloating)):
        raise LoopDecouplingGateError(f"{name} must be a real scalar, got {type(value).__name__}")
    if not isinstance(value, (int, float, np.integer, np.floating)):
        raise LoopDecouplingGateError(f"{name} must be a real scalar, got {type(value).__name__}")
    try:
        out = float(value)
    except (OverflowError, ValueError, TypeError) as exc:
        raise LoopDecouplingGateError(f"{name} must be finite, got {value!r}") from exc
    if not np.isfinite(out):
        raise LoopDecouplingGateError(f"{name} must be finite, got {out!r}")
    return out


def _as_f64_array(value: object, name: str, *, ndim: int) -> NDArray[np.float64]:
    if isinstance(value, (str, bytes)) or value is None:
        raise LoopDecouplingGateError(f"{name} must be a numeric array")
    try:
        arr = np.asarray(value)
    except ValueError as exc:
        raise LoopDecouplingGateError(f"{name} must be a rectangular numeric array") from exc
    if np.issubdtype(arr.dtype, np.bool_) or np.issubdtype(arr.dtype, np.complexfloating):
        raise LoopDecouplingGateError(f"{name} cannot have bool or complex dtype ({arr.dtype})")
    if arr.dtype == object:
        vals = [_as_f64_scalar(elem, f"{name}[]") for elem in arr.flat]
        out = np.asarray(vals, dtype=np.float64).reshape(arr.shape)
    elif np.issubdtype(arr.dtype, np.integer) or np.issubdtype(arr.dtype, np.floating):
        out = np.array(arr, dtype=np.float64, copy=True)
    else:
        raise LoopDecouplingGateError(f"{name} has unsupported dtype {arr.dtype}")
    _require(out.ndim == ndim, LoopDecouplingGateError, f"{name} must be {ndim}D, got {out.ndim}D")
    _require(bool(np.all(np.isfinite(out))), LoopDecouplingGateError, f"{name} contains non-finite")
    return out


def _freeze(arr: NDArray[np.floating]) -> NDArray[np.float64]:
    out = np.array(arr, dtype=np.float64, copy=True)
    out.setflags(write=False)
    return out


@dataclass(frozen=True)
class VelocityPartition:
    """Pelvis-rooted velocity partition ``v = [v_fb; v_lower; v_upper]``."""

    n_fb: int
    n_lower: int
    n_upper: int

    def __post_init__(self) -> None:
        n_fb = _as_strict_int(self.n_fb, "n_fb")
        n_lower = _as_strict_int(self.n_lower, "n_lower")
        n_upper = _as_strict_int(self.n_upper, "n_upper")
        _require(n_fb == 6, LoopDecouplingGateError, f"n_fb must equal 6, got {n_fb}")
        _require(n_lower >= 1, LoopDecouplingGateError, f"n_lower must be >= 1, got {n_lower}")
        _require(n_upper >= 1, LoopDecouplingGateError, f"n_upper must be >= 1, got {n_upper}")
        object.__setattr__(self, "n_fb", n_fb)
        object.__setattr__(self, "n_lower", n_lower)
        object.__setattr__(self, "n_upper", n_upper)

    @property
    def n_v(self) -> int:
        """Total generalized velocity dimension."""
        return self.n_fb + self.n_lower + self.n_upper


@dataclass(frozen=True)
class ConditioningReport:
    """Immutable SVD rank and 2-norm condition-number report."""

    rank: int
    expected_rank: int
    sigma_min: float
    sigma_max: float
    cond: float
    max_cond: float
    passed: bool


@dataclass(frozen=True)
class LoopDecouplingGateReport:
    """Immutable verification report for pelvis-rooted decoupling & GRF closure."""

    n_v: int
    b_fb_max_abs: float
    j_grip_fb_max_abs: float
    fb_residual_inf: float
    grf_leak_inf: float
    grf_min_norm: NDArray[np.float64]
    grf_conditioning: ConditioningReport
    grip_conditioning: ConditioningReport
    decoupled: bool


def check_matrix_conditioning(
    mat: NDArray[np.float64],
    *,
    expected_rank: int,
    max_cond: float = 1e8,
    rcond: float = 1e-12,
    name: str = "matrix",
) -> ConditioningReport:
    """Compute SVD singular values in float64 and enforce rank and condition-number bounds."""
    arr = _as_f64_array(mat, name, ndim=2)
    _require(
        arr.shape[0] >= 1 and arr.shape[1] >= 1,
        LoopDecouplingGateError,
        f"{name} must be non-empty, got {arr.shape}",
    )
    exp_rank = _as_strict_int(expected_rank, "expected_rank")
    _require(
        1 <= exp_rank <= min(arr.shape),
        LoopDecouplingGateError,
        f"expected_rank {exp_rank} out of bounds for shape {arr.shape}",
    )
    max_cond_f = _as_f64_scalar(max_cond, "max_cond")
    _require(max_cond_f >= 1.0, LoopDecouplingGateError, "max_cond must be >= 1.0")
    rcond_f = _as_f64_scalar(rcond, "rcond")
    _require(0.0 < rcond_f < 1.0, LoopDecouplingGateError, "rcond must be in (0.0, 1.0)")

    s = np.linalg.svd(arr, compute_uv=False)
    sigma_max = float(s[0])
    rank = int(np.sum(s > rcond_f * sigma_max))
    _require(
        rank == exp_rank,
        MatrixConditioningError,
        f"{name}: rank {rank} != expected {exp_rank}",
    )
    sigma_min = float(s[exp_rank - 1])
    _require(sigma_min > 0.0, MatrixConditioningError, f"{name}: sigma_min must be positive")
    cond = sigma_max / sigma_min
    _require(
        cond <= max_cond_f,
        MatrixConditioningError,
        f"{name}: cond {cond:.3e} > max_cond {max_cond_f:.3e}",
    )
    return ConditioningReport(
        rank=rank,
        expected_rank=exp_rank,
        sigma_min=sigma_min,
        sigma_max=sigma_max,
        cond=cond,
        max_cond=max_cond_f,
        passed=True,
    )


def verify_loop_decoupling_observability_gate(
    M_fb: NDArray[np.float64],
    h_fb: NDArray[np.float64],
    dv: NDArray[np.float64],
    B: NDArray[np.float64],
    u: NDArray[np.float64],
    J_grf_fb: NDArray[np.float64],
    lambda_grf: NDArray[np.float64],
    J_grip: NDArray[np.float64],
    lambda_grip: NDArray[np.float64],
    partition: VelocityPartition,
    *,
    max_grf_cond: float = 1e8,
    max_grip_cond: float = 1e8,
    rcond: float = 1e-12,
    zero_tol: float = 1e-12,
    residual_tol: float = 1e-11,
) -> LoopDecouplingGateReport:
    """Verify pelvis-rooted upper/lower closed-loop decoupling and GRF observability."""
    _require(
        isinstance(partition, VelocityPartition),
        LoopDecouplingGateError,
        "partition must be a VelocityPartition",
    )
    max_grf_c = _as_f64_scalar(max_grf_cond, "max_grf_cond")
    max_grip_c = _as_f64_scalar(max_grip_cond, "max_grip_cond")
    rcond_f = _as_f64_scalar(rcond, "rcond")
    zero_tol_f = _as_f64_scalar(zero_tol, "zero_tol")
    res_tol_f = _as_f64_scalar(residual_tol, "residual_tol")
    _require(max_grf_c >= 1.0, LoopDecouplingGateError, "max_grf_cond must be >= 1.0")
    _require(max_grip_c >= 1.0, LoopDecouplingGateError, "max_grip_cond must be >= 1.0")
    _require(0.0 < rcond_f < 1.0, LoopDecouplingGateError, "rcond must be in (0.0, 1.0)")
    _require(zero_tol_f >= 0.0, LoopDecouplingGateError, "zero_tol must be >= 0.0")
    _require(res_tol_f >= 0.0, LoopDecouplingGateError, "residual_tol must be >= 0.0")

    n_v = partition.n_v
    M_fb_a = _as_f64_array(M_fb, "M_fb", ndim=2)
    h_fb_a = _as_f64_array(h_fb, "h_fb", ndim=1)
    dv_a = _as_f64_array(dv, "dv", ndim=1)
    B_a = _as_f64_array(B, "B", ndim=2)
    u_a = _as_f64_array(u, "u", ndim=1)
    J_grf_a = _as_f64_array(J_grf_fb, "J_grf_fb", ndim=2)
    lam_grf_a = _as_f64_array(lambda_grf, "lambda_grf", ndim=1)
    J_grip_a = _as_f64_array(J_grip, "J_grip", ndim=2)
    lam_grip_a = _as_f64_array(lambda_grip, "lambda_grip", ndim=1)

    _require(M_fb_a.shape == (6, n_v), LoopDecouplingGateError, f"M_fb must be (6, {n_v})")
    _require(h_fb_a.shape == (6,), LoopDecouplingGateError, "h_fb must be (6,)")
    _require(dv_a.shape == (n_v,), LoopDecouplingGateError, f"dv must be ({n_v},)")
    _require(
        B_a.shape[0] == n_v and B_a.shape[1] >= 1,
        LoopDecouplingGateError,
        f"B must be ({n_v}, n_u>=1)",
    )
    _require(u_a.shape == (B_a.shape[1],), LoopDecouplingGateError, "u length mismatch with B")
    _require(
        J_grf_a.shape[0] >= 6 and J_grf_a.shape[1] == 6,
        LoopDecouplingGateError,
        "J_grf_fb must be (m_grf>=6, 6)",
    )
    _require(
        lam_grf_a.shape == (J_grf_a.shape[0],),
        LoopDecouplingGateError,
        "lambda_grf length mismatch with J_grf_fb",
    )
    m_grip = J_grip_a.shape[0]
    _require(
        1 <= m_grip <= partition.n_upper and J_grip_a.shape[1] == n_v,
        LoopDecouplingGateError,
        f"J_grip must be (1..{partition.n_upper}, {n_v})",
    )
    _require(
        lam_grip_a.shape == (m_grip,),
        LoopDecouplingGateError,
        "lambda_grip length mismatch with J_grip",
    )

    B_fb = B_a[:6, :]
    b_fb_max_abs = float(np.max(np.abs(B_fb)))
    _require(
        b_fb_max_abs <= zero_tol_f,
        BlockDecouplingViolationError,
        f"B_fb coupling {b_fb_max_abs:.3e} > zero_tol {zero_tol_f:.3e}",
    )

    J_grip_fb = J_grip_a[:, :6]
    j_grip_fb_max_abs = float(np.max(np.abs(J_grip_fb)))
    _require(
        j_grip_fb_max_abs <= zero_tol_f,
        BlockDecouplingViolationError,
        f"J_grip,fb coupling {j_grip_fb_max_abs:.3e} > zero_tol {zero_tol_f:.3e}",
    )

    grf_cond = check_matrix_conditioning(
        J_grf_a.T,
        expected_rank=6,
        max_cond=max_grf_c,
        rcond=rcond_f,
        name="J_grf_fb.T",
    )
    J_grip_U = J_grip_a[:, 6 + partition.n_lower :]
    grip_cond = check_matrix_conditioning(
        J_grip_U,
        expected_rank=m_grip,
        max_cond=max_grip_c,
        rcond=rcond_f,
        name="J_grip_U",
    )

    lhs = M_fb_a @ dv_a + h_fb_a
    rhs = B_fb @ u_a + J_grf_a.T @ lam_grf_a + J_grip_fb.T @ lam_grip_a
    fb_residual_inf = float(np.max(np.abs(lhs - rhs)))
    _require(
        fb_residual_inf <= res_tol_f,
        BlockDecouplingViolationError,
        f"floating-base wrench residual {fb_residual_inf:.3e} > residual_tol {res_tol_f:.3e}",
    )

    w_net_with_grip = lhs - B_fb @ u_a - J_grip_fb.T @ lam_grip_a
    w_net_zero_grip = lhs - B_fb @ u_a
    grf_min_norm, _, _, _ = np.linalg.lstsq(J_grf_a.T, w_net_with_grip, rcond=rcond_f)
    grf_zero_grip, _, _, _ = np.linalg.lstsq(J_grf_a.T, w_net_zero_grip, rcond=rcond_f)
    grf_leak_inf = float(np.max(np.abs(grf_min_norm - grf_zero_grip)))
    _require(
        grf_leak_inf <= res_tol_f,
        BlockDecouplingViolationError,
        f"GRF grip leak {grf_leak_inf:.3e} > residual_tol {res_tol_f:.3e}",
    )

    frozen_grf = _freeze(grf_min_norm)
    _require(
        bool(np.all(np.isfinite(frozen_grf))) and frozen_grf.flags.writeable is False,
        LoopDecouplingGateError,
        "postcondition failed: grf_min_norm must be finite and read-only",
    )
    return LoopDecouplingGateReport(
        n_v=n_v,
        b_fb_max_abs=b_fb_max_abs,
        j_grip_fb_max_abs=j_grip_fb_max_abs,
        fb_residual_inf=fb_residual_inf,
        grf_leak_inf=grf_leak_inf,
        grf_min_norm=frozen_grf,
        grf_conditioning=grf_cond,
        grip_conditioning=grip_cond,
        decoupled=True,
    )
