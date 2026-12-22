"""ZTCF + control-only ZVCF additive decomposition (#5122): v_dot = ztcf + (zvcf(u)-zvcf(0))."""

from __future__ import annotations

from dataclasses import dataclass
from typing import cast

import numpy as np
from scipy.linalg import cho_factor, cho_solve

SYM_TOL = RANK_TOL = ORTHO_TOL = 1e-12


def _checked(name: str, value: object) -> np.ndarray:
    """Coerce *value* to a finite float64 ndarray or raise ValueError."""
    arr = np.asarray(value)
    if arr.dtype.kind not in "fiu":
        raise ValueError(f"{name} must be a real finite float64 array")
    arr = arr.astype(np.float64, copy=False)
    if not np.all(np.isfinite(arr)):
        raise ValueError(f"{name} must be finite")
    return arr


def _eps(eps: float) -> float:
    """Validate finite regularization parameter in [0.0, 1.0]."""
    value = float(eps)
    if not np.isfinite(value) or not 0.0 <= value <= 1.0:
        raise ValueError("eps must be finite with 0.0 <= eps <= 1.0")
    return value


def _spd(name: str, matrix: np.ndarray) -> tuple[np.ndarray, bool]:
    """Validate symmetry and positive definiteness via Cholesky factorization."""
    if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
        raise ValueError(f"{name} must be square SPD")
    if np.linalg.norm(matrix - matrix.T) > SYM_TOL:
        raise ValueError(f"{name} must be symmetric positive definite (SPD)")
    try:
        return cast("tuple[np.ndarray, bool]", cho_factor(matrix, lower=True))
    except np.linalg.LinAlgError as exc:
        raise ValueError(f"{name} must be positive definite (SPD)") from exc


def _validate_M_J(M: np.ndarray, J: np.ndarray, eps: float) -> None:
    """SPD check on M; full row rank of J when eps == 0."""
    _spd("M", M)
    if eps == 0.0 and J.shape[0] > 0 and np.linalg.svd(J, compute_uv=False)[-1] <= RANK_TOL:
        raise ValueError("J is rank deficient; require eps > 0 or full row rank")


def compute_nullspace_projector(M: np.ndarray, J: np.ndarray, eps: float = 0.0) -> np.ndarray:
    """P_N = I - M^{-1} J^T W_eps^{-1} J, W_eps = J M^{-1} J^T + eps I."""
    M_arr, J_arr, eps_value = _checked("M", M), _checked("J", J), _eps(eps)
    if J_arr.ndim != 2 or M_arr.shape != (J_arr.shape[1], J_arr.shape[1]):
        raise ValueError("shape mismatch: M (n_v, n_v) and J (m, n_v) required")
    _validate_M_J(M_arr, J_arr, eps_value)
    if J_arr.shape[0] == 0:
        return np.eye(M_arr.shape[0], dtype=np.float64)
    Minv_JT = cho_solve(_spd("M", M_arr), J_arr.T)
    W = J_arr @ Minv_JT + eps_value * np.eye(J_arr.shape[0])
    P_N = np.eye(M_arr.shape[0]) - Minv_JT @ cho_solve(_spd("W_eps", W), J_arr)
    if not np.all(np.isfinite(P_N)):
        raise ValueError("P_N must be finite")
    return np.asarray(P_N, dtype=np.float64)


@dataclass(frozen=True)
class DynamicsStateInputs:
    """Pre-validated dynamics arrays at one state (DbC boundary)."""

    q: np.ndarray
    v: np.ndarray
    u: np.ndarray
    M: np.ndarray
    B: np.ndarray
    J: np.ndarray
    J_dot_v: np.ndarray
    C_v: np.ndarray
    g: np.ndarray
    k: np.ndarray
    D_v: np.ndarray
    p: np.ndarray
    eps: float = 0.0

    def __post_init__(self) -> None:
        """Coerce and validate every field; raise ValueError on violation."""
        for name in ("q", "v", "u", "M", "B", "J", "J_dot_v", "C_v", "g", "k", "D_v", "p"):
            object.__setattr__(self, name, _checked(name, getattr(self, name)))
        object.__setattr__(self, "eps", _eps(self.eps))
        if self.q.ndim != 1 or self.v.ndim != 1 or self.u.ndim != 1:
            raise ValueError("shape mismatch: q, v, u must be 1-D finite vectors")
        n_v = self.v.shape[0]
        for name in ("C_v", "g", "k", "D_v", "p"):
            if getattr(self, name).shape != (n_v,):
                raise ValueError(f"shape mismatch: {name} must be ({n_v},)")
        if self.M.shape != (n_v, n_v):
            raise ValueError(f"shape mismatch: M must be ({n_v}, {n_v})")
        if self.B.ndim != 2 or self.B.shape[0] != n_v or self.J.ndim != 2 or self.J.shape[1] != n_v:
            raise ValueError("shape mismatch: B (n_v, n_u) and J (m, n_v) required")
        if self.J_dot_v.shape != (self.J.shape[0],):
            raise ValueError("shape mismatch: J_dot_v must be (m,)")
        _validate_M_J(self.M, self.J, self.eps)

    @property
    def projector(self) -> np.ndarray:
        """Return the dynamically consistent null-space projector P_N(q)."""
        return compute_nullspace_projector(M=self.M, J=self.J, eps=self.eps)

    def solve_M(self, rhs: np.ndarray) -> np.ndarray:
        """Solve M a = rhs by Cholesky; result must be finite float64."""
        result = np.asarray(cho_solve(_spd("M", self.M), _checked("rhs", rhs)), dtype=np.float64)
        if not np.all(np.isfinite(result)):
            raise ValueError("solve result must be finite")
        return result

    def drift_rhs(self) -> np.ndarray:
        """-(P_N^T h + J^T W_eps^{-1} J_dot_v); h counts gravity/preload once."""
        h = self.C_v + self.g + self.k + self.D_v - self.p
        W = self.J @ cho_solve(_spd("M", self.M), self.J.T) + self.eps * np.eye(self.J.shape[0])
        curv = self.J.T @ cho_solve(_spd("W_eps", W), self.J_dot_v)
        return np.asarray(-(self.projector.T @ h + curv), dtype=np.float64)


def _vec(name: str, arr: np.ndarray, want: tuple[int, ...]) -> np.ndarray:
    """Validate a 1-D argument against the expected shape."""
    checked = _checked(name, arr)
    if checked.shape != want:
        raise ValueError(f"shape mismatch: {name} must be {want}")
    return checked


def _require_consistent(name: str, actual: np.ndarray, expected: np.ndarray) -> np.ndarray:
    """Fail closed unless *actual* exactly equals the state held in ``inputs``.

    Precondition (DbC): state arguments select where ``inputs`` was evaluated,
    so a value mismatch means the precomputed arrays describe another state.
    """
    if not np.array_equal(actual, expected):
        raise ValueError(f"state mismatch: {name} must equal inputs state")
    return actual


def ztcf(x: np.ndarray, inputs: DynamicsStateInputs) -> np.ndarray:
    """Zero-torque counterfactual acceleration ztcf(x)_v, x = [q; v].

    Raises ValueError if *x* does not exactly equal ``[inputs.q; inputs.v]``.
    """
    x_arr = _vec("x", x, (inputs.q.shape[0] + inputs.v.shape[0],))
    _require_consistent("x", x_arr, np.concatenate([inputs.q, inputs.v]))
    return inputs.solve_M(inputs.drift_rhs())


def zvcf(q: np.ndarray, u: np.ndarray, inputs: DynamicsStateInputs) -> np.ndarray:
    """Zero-velocity control leverage zvcf(q, u)_v; excludes preload p.

    *q* must exactly equal ``inputs.q`` and *u* must equal ``inputs.u``,
    except the canonical zero control of the decomposition identity
    ``zvcf(q, u) - zvcf(q, 0)``, which is always accepted.
    """
    _require_consistent("q", _vec("q", q, inputs.q.shape), inputs.q)
    u_arr = _vec("u", u, inputs.u.shape)
    if not np.array_equal(u_arr, inputs.u) and np.any(u_arr != 0.0):
        raise ValueError("state mismatch: u must equal inputs.u or the zero control")
    return inputs.solve_M(inputs.projector.T @ (inputs.B @ u_arr - inputs.g - inputs.k))


def zvbl(q: np.ndarray, inputs: DynamicsStateInputs) -> np.ndarray:
    """Zero-velocity zero-torque baseline zvbl(q)_v; includes preload p.

    Raises ValueError if *q* does not exactly equal ``inputs.q``.
    """
    _require_consistent("q", _vec("q", q, inputs.q.shape), inputs.q)
    return inputs.solve_M(-(inputs.projector.T @ (inputs.g + inputs.k - inputs.p)))


def _block_oracle_acceleration(inputs: DynamicsStateInputs, u: np.ndarray) -> np.ndarray:
    """Solve the constrained equations of motion directly from the raw inputs.

    ``[[M, J^T], [J, -eps I]] [a; lam] = [B u - h; -J_dot_v]``; ``eps`` is the
    same Tikhonov term as in W_eps. This is the independent route of the gate:
    it must never call ``drift_rhs``, ``projector`` or ``solve_M``.
    """
    n_v, m = inputs.v.shape[0], inputs.J.shape[0]
    h = inputs.C_v + inputs.g + inputs.k + inputs.D_v - inputs.p
    system = np.block([[inputs.M, inputs.J.T], [inputs.J, -inputs.eps * np.eye(m)]])
    rhs = np.concatenate([inputs.B @ u - h, -inputs.J_dot_v])
    return _checked("oracle acceleration", np.linalg.solve(system, rhs)[:n_v])


@dataclass(frozen=True)
class AdditiveDecompositionReport:
    """Pointwise additive decomposition checked against the block-system oracle.

    ``a_total`` is the oracle's total acceleration, ``residual_inf`` the closure
    error against it, and ``drift_residual`` the signed ``ztcf - oracle(u=0)``.
    """

    ok: bool
    residual_inf: float
    drift_residual: np.ndarray
    a_total: np.ndarray
    a_ztcf: np.ndarray
    a_ctrl: np.ndarray


def verify_additive_decomposition(
    inputs: DynamicsStateInputs, atol: float = 1e-10
) -> AdditiveDecompositionReport:
    """Check ztcf and ztcf + (zvcf(u) - zvcf(0)) against an independent oracle.

    Both the drift alone and the total (INV-5122-01) are compared with a direct
    solve of the constrained block system, so a reversed or scaled drift raises
    AssertionError instead of cancelling (#6244).
    """
    if not np.isfinite(atol) or float(atol) <= 0.0:
        raise ValueError("atol must be finite and positive")
    x = np.concatenate([inputs.q, inputs.v])
    a_ztcf = ztcf(x, inputs)
    a_zvcf_u = zvcf(inputs.q, inputs.u, inputs)
    a_zvcf_0 = zvcf(inputs.q, np.zeros_like(inputs.u), inputs)
    a_ctrl = a_zvcf_u - a_zvcf_0
    if inputs.eps == 0.0 and np.linalg.norm(inputs.J @ a_ctrl, ord=np.inf) > ORTHO_TOL:
        raise AssertionError("control acceleration violates constraint null space")
    drift_residual = a_ztcf - _block_oracle_acceleration(inputs, np.zeros_like(inputs.u))
    if np.linalg.norm(drift_residual, ord=np.inf) > float(atol):
        raise AssertionError(f"signed drift residual {drift_residual} exceeds tolerance")
    a_total = _block_oracle_acceleration(inputs, inputs.u)
    residual = float(np.linalg.norm(a_total - (a_ztcf + a_ctrl), ord=np.inf))
    if residual > float(atol):
        raise AssertionError(f"additive decomposition residual {residual} exceeds tolerance")
    return AdditiveDecompositionReport(
        ok=True,
        residual_inf=residual,
        drift_residual=drift_residual,
        a_total=a_total,
        a_ztcf=a_ztcf,
        a_ctrl=a_ctrl,
    )
