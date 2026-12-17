"""12D forced Euler-Poincare variational dynamics on TSE(3) and Lie-Midpoint benchmark (#5186)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from scipy.linalg import cho_factor, cho_solve

from src.tools.se3_variational import ad_se3, adjoint_se3, exp_se3, validate_se3
from src.tools.so3_tangent_transform import so3_hat

type MatF = NDArray[np.float64]
type ChoFactor = tuple[MatF, bool]


class ForcedVariationalError(ValueError):
    """Raised when an SE(3) forced variational input or solver invariant fails."""


@dataclass(frozen=True)
class LieMidpointRollout:
    """Immutable trajectory returned by ``rollout_se3_lie_midpoint``."""

    poses: MatF
    twists_body: MatF
    kinetic_energy: MatF
    spatial_momentum: MatF


def _as_f64(x: object, shape: tuple[int, ...] | None, name: str) -> MatF:
    """Return a fresh float64 copy of ``x``; reject bool/complex/non-finite or a shape breach."""
    if isinstance(x, (bool, np.bool_)):
        raise ForcedVariationalError(f"{name} must be numeric, not bool")
    raw = np.asarray(x)
    if (
        np.issubdtype(raw.dtype, np.bool_)
        or np.issubdtype(raw.dtype, np.complexfloating)
        or not np.issubdtype(raw.dtype, np.number)
    ):
        raise ForcedVariationalError(f"{name} must be real numeric, got {raw.dtype}")
    arr = np.asarray(raw, dtype=np.float64)
    if (shape is not None and arr.shape != shape) or not np.isfinite(arr).all():
        raise ForcedVariationalError(f"{name} must be finite with shape {shape or arr.shape}")
    return arr.copy()


def _as_mat2d(x: object, rows: int, name: str) -> MatF:
    """Return ``x`` as a finite float64 2D array with ``rows`` rows and at least one column."""
    arr = _as_f64(x, None, name)
    if arr.ndim != 2 or arr.shape[0] != rows or arr.shape[1] < 1:
        raise ForcedVariationalError(f"{name} must have shape ({rows}, m>=1), got {arr.shape}")
    return arr


def _cho_spd6(spatial_inertia: object) -> tuple[MatF, ChoFactor]:
    """Return ``(I_b, Cholesky factor)``; pre: symmetric positive definite 6x6, else raise."""
    i_b = _as_f64(spatial_inertia, (6, 6), "spatial_inertia")
    if float(np.linalg.norm(i_b - i_b.T, ord="fro")) > 1.0e-12:
        raise ForcedVariationalError("spatial_inertia must be symmetric")
    try:
        cho = cho_factor(np.reshape(0.5 * (i_b + i_b.T), (6, 6)), lower=True, check_finite=False)
    except np.linalg.LinAlgError as exc:
        raise ForcedVariationalError("spatial_inertia must be positive definite") from exc
    return i_b, (np.asarray(cho[0], dtype=np.float64), bool(cho[1]))


def _validate_pose(pose: object) -> MatF:
    """Return ``pose`` as a proper SE(3) matrix; contract breaches raise the module error."""
    try:
        return validate_se3(_as_f64(pose, (4, 4), "pose"))
    except ValueError as exc:
        raise ForcedVariationalError(str(exc)) from exc


def coadjoint_momentum_jacobian(spatial_inertia: object, xi_body: object) -> MatF:
    """Return ``D_coad(xi) = ad_xi^T I_b + K_coad(I_b xi)``."""
    i_b, _ = _cho_spd6(spatial_inertia)
    xi = _as_f64(xi_body, (6,), "xi_body")
    mu = i_b @ xi
    mu_w, mu_v = so3_hat(mu[:3]), so3_hat(mu[3:])
    k_coad = np.block([[mu_w, mu_v], [mu_v, np.zeros((3, 3), dtype=np.float64)]])
    return np.asarray(ad_se3(xi).T @ i_b + k_coad, dtype=np.float64)


def euler_poincare_se3_accel(
    spatial_inertia: object, xi_body: object, control_matrix: object, u_ctrl: object
) -> MatF:
    """Compute ``xi_dot = I_b^{-1} (ad_xi^T I_b xi + B_b u)`` via Cholesky solve."""
    i_b, cho = _cho_spd6(spatial_inertia)
    xi = _as_f64(xi_body, (6,), "xi_body")
    b_mat = _as_mat2d(control_matrix, 6, "control_matrix")
    rhs = ad_se3(xi).T @ (i_b @ xi) + b_mat @ _as_f64(u_ctrl, (b_mat.shape[1],), "u_ctrl")
    return np.asarray(cho_solve(cho, rhs, check_finite=False), dtype=np.float64)


def forced_se3_variational_matrices(
    spatial_inertia: object, xi_body: object, control_matrix: object
) -> tuple[MatF, MatF]:
    """Return left-trivialized 12D variational matrices ``(A_{12,L}, B_{12,L})``."""
    i_b, cho = _cho_spd6(spatial_inertia)
    xi, b_mat = _as_f64(xi_body, (6,), "xi_body"), _as_mat2d(control_matrix, 6, "control_matrix")
    a12 = np.zeros((12, 12), dtype=np.float64)
    a12[:6, :6], a12[:6, 6:] = -ad_se3(xi), np.eye(6, dtype=np.float64)
    a12[6:, 6:] = cho_solve(cho, coadjoint_momentum_jacobian(i_b, xi), check_finite=False)
    b12 = np.vstack([np.zeros((6, b_mat.shape[1])), cho_solve(cho, b_mat, check_finite=False)])
    return a12, b12


def se3_phase_trivialization_map(
    pose: object, xi_body: object, xi_body_dot: object
) -> tuple[MatF, MatF, MatF]:
    """Return ``(T_{L->R}, T_dot_{L->R}, T_{L->R}^{-1})`` on ``TSE(3)``."""
    x = _validate_pose(pose)
    xi, xi_dot = _as_f64(xi_body, (6,), "xi_body"), _as_f64(xi_body_dot, (6,), "xi_body_dot")
    ad_x, ad_x_inv = adjoint_se3(x), adjoint_se3(np.linalg.inv(x))
    ad_xi, ad_xi_dot = ad_se3(xi), ad_se3(xi_dot)
    z6 = np.zeros((6, 6), dtype=np.float64)
    t_lr = np.block([[ad_x, z6], [-ad_x @ ad_xi, ad_x]])
    t_dot = np.block([[ad_x @ ad_xi, z6], [-ad_x @ (ad_xi @ ad_xi + ad_xi_dot), ad_x @ ad_xi]])
    t_inv = np.block([[ad_x_inv, z6], [ad_xi @ ad_x_inv, ad_x_inv]])
    if float(np.linalg.norm(t_lr @ t_inv - np.eye(12), ord="fro")) > 1.0e-13:
        raise ForcedVariationalError("T_{L->R} inverse check exceeded tolerance")
    return t_lr, t_dot, t_inv


def transform_forced_se3_variational(
    a12_left: object, b12_left: object, pose: object, xi_body: object, xi_body_dot: object
) -> tuple[MatF, MatF]:
    """Map left-trivialized ``(A_{12,L}, B_{12,L})`` to right-trivialized matrices."""
    a12 = _as_f64(a12_left, (12, 12), "a12_left")
    b12 = _as_mat2d(b12_left, 12, "b12_left")
    t_lr, t_dot, t_inv = se3_phase_trivialization_map(pose, xi_body, xi_body_dot)
    return (
        np.asarray((t_dot + t_lr @ a12) @ t_inv, dtype=np.float64),
        np.asarray(t_lr @ b12, dtype=np.float64),
    )


def _midpoint_step(i_b: MatF, xi_k: MatF, dt: float, tau_k: MatF) -> MatF:
    """Advance one implicit Lie-midpoint twist step via damped exact-Newton iteration."""
    xi_next = xi_k.copy()
    for _ in range(20):
        xi_mid = 0.5 * (xi_k + xi_next)
        res = i_b @ (xi_next - xi_k) - dt * (ad_se3(xi_mid).T @ (i_b @ xi_mid) + tau_k)
        res_norm = float(np.linalg.norm(res, ord=np.inf))
        if res_norm <= 1.0e-13:
            return xi_next
        jac = i_b - 0.5 * dt * coadjoint_momentum_jacobian(i_b, xi_mid)
        try:
            delta = np.linalg.solve(jac, -res)
        except np.linalg.LinAlgError as exc:
            raise ForcedVariationalError("Lie-midpoint Newton Jacobian is singular") from exc
        alpha = 1.0
        while alpha >= 1.0 / 64.0:
            cand = xi_next + alpha * delta
            c_mid = 0.5 * (xi_k + cand)
            c_res = i_b @ (cand - xi_k) - dt * (ad_se3(c_mid).T @ (i_b @ c_mid) + tau_k)
            if float(np.linalg.norm(c_res, ord=np.inf)) < res_norm:
                xi_next = cand
                break
            alpha *= 0.5
        else:
            xi_next = xi_next + delta
    raise ForcedVariationalError("Lie-midpoint Newton failed to converge")


def _validate_forcing(
    control_matrix: object | None, u_schedule: object | None, n_steps: int
) -> MatF | None:
    """Return per-step body torques ``(n_steps, 6)``, or ``None`` for the free-rotation case."""
    if control_matrix is None and u_schedule is None:
        return None
    if control_matrix is None or u_schedule is None:
        raise ForcedVariationalError("control_matrix and u_schedule must be provided together")
    b_mat = _as_mat2d(control_matrix, 6, "control_matrix")
    return np.asarray(_as_f64(u_schedule, (n_steps, b_mat.shape[1]), "u_schedule") @ b_mat.T)


def rollout_se3_lie_midpoint(
    pose0: object,
    xi_body0: object,
    spatial_inertia: object,
    dt: float,
    n_steps: int,
    control_matrix: object | None = None,
    u_schedule: object | None = None,
) -> LieMidpointRollout:
    """Integrate SE(3) Euler-Poincare dynamics with the implicit Lie-midpoint rule."""
    x0, xi0 = _validate_pose(pose0), _as_f64(xi_body0, (6,), "xi_body0")
    i_b, _ = _cho_spd6(spatial_inertia)
    dt_f = float(_as_f64(dt, (), "dt"))
    if dt_f <= 0.0:
        raise ForcedVariationalError("dt must be strictly positive")
    if isinstance(n_steps, (bool, np.bool_)) or not isinstance(n_steps, int) or n_steps < 1:
        raise ForcedVariationalError("n_steps must be a positive integer")
    tau = _validate_forcing(control_matrix, u_schedule, n_steps)
    poses = np.empty((n_steps + 1, 4, 4), dtype=np.float64)
    twists = np.empty((n_steps + 1, 6), dtype=np.float64)
    energies, momenta = (
        np.empty(n_steps + 1, dtype=np.float64),
        np.empty((n_steps + 1, 6), dtype=np.float64),
    )
    zero_tau = np.zeros(6, dtype=np.float64)
    poses[0], twists[0] = x0, xi0
    energies[0] = 0.5 * float(xi0 @ (i_b @ xi0))
    momenta[0] = adjoint_se3(np.linalg.inv(x0)).T @ (i_b @ xi0)
    for k in range(n_steps):
        xi_next = _midpoint_step(i_b, twists[k], dt_f, zero_tau if tau is None else tau[k])
        x_next = poses[k] @ exp_se3(dt_f * 0.5 * (twists[k] + xi_next))
        poses[k + 1], twists[k + 1] = x_next, xi_next
        energies[k + 1] = 0.5 * float(xi_next @ (i_b @ xi_next))
        momenta[k + 1] = adjoint_se3(np.linalg.inv(x_next)).T @ (i_b @ xi_next)
    return LieMidpointRollout(poses, twists, energies, momenta)
