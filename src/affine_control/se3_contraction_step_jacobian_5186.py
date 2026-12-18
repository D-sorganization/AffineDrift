"""SO(3)/SE(3) right-Jacobian, exact discrete step-Jacobian, and contraction verifier."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy.linalg import expm

_SMALL_RAD = 1.0e-4
_MAX_JR_INV_RAD = 2.0 * math.pi - 1.0e-3
_ORTHO_TOL = 1.0e-10
FloatArray = NDArray[np.float64]


class LieContractionContractError(ValueError):
    """Fail-closed DbC error for #5186 SE(3) step-Jacobian and contraction checks."""


@dataclass(frozen=True)
class StepJacobianReport:
    """Immutable report for an exact SE(3) discrete retraction step."""

    x_next: FloatArray
    f_state: FloatArray
    f_twist: FloatArray
    so3_ortho_err: float


@dataclass(frozen=True)
class ContractionCertificate:
    """Certificate for differential contraction along a trivialized tangent trajectory."""

    certified: bool
    rate_lambda: float
    alpha_min: float
    alpha_max: float
    overshoot_kappa: float
    max_lmi_eig: float


@dataclass(frozen=True)
class StmContractionBoundReport:
    """Empirical state-transition-matrix contraction bound verification report."""

    all_steps_within_bound: bool
    max_metric_slack: float
    terminal_phi: FloatArray


def _require(condition: bool, message: str) -> None:
    """Raise the fail-closed contract error unless ``condition`` holds."""
    if not condition:
        raise LieContractionContractError(message)


def _freeze(arr: FloatArray) -> FloatArray:
    """Return a private read-only float64 copy of ``arr``."""
    out = np.array(arr, dtype=np.float64, copy=True)
    out.flags.writeable = False
    return out


def _scalar_f64(value: Any, name: str, *, strictly_pos: bool = False) -> float:
    """Validate ``value`` as a finite real scalar and return it as ``float``."""
    _require(
        not isinstance(value, (bool, np.bool_, complex, np.complexfloating))
        and isinstance(value, (int, float, np.integer, np.floating)),
        f"{name} must be a real finite scalar",
    )
    try:
        val = float(value)
    except OverflowError as exc:
        raise LieContractionContractError(f"{name} is out of float64 range") from exc
    _require(math.isfinite(val), f"{name} must be finite")
    _require(val > 0.0 if strictly_pos else val >= 0.0, f"{name} out of range: {val}")
    return val


def _arr_f64(value: Any, name: str, shape: tuple[int, ...] | None) -> FloatArray:
    """Validate ``value`` as a finite real array with optional required ``shape``."""
    try:
        raw = np.asarray(value)
    except (TypeError, ValueError) as exc:
        raise LieContractionContractError(f"{name} is not array-like") from exc
    _require(raw.dtype.kind not in ("b", "c", "U", "S", "V"), f"{name} has invalid dtype")
    if raw.dtype == object:
        for item in raw.flat:
            _require(
                not isinstance(item, (bool, np.bool_, complex, np.complexfloating))
                and isinstance(item, (int, float, np.integer, np.floating)),
                f"{name} contains non-real or boolean element",
            )
    try:
        arr = np.asarray(raw, dtype=np.float64)
    except OverflowError as exc:
        raise LieContractionContractError(f"{name} is out of float64 range") from exc
    _require(bool(np.all(np.isfinite(arr))), f"{name} must be finite")
    if shape is not None:
        _require(arr.shape == shape, f"{name} must have shape {shape}")
    return arr


def _hat3(v: FloatArray) -> FloatArray:
    """Return the skew-symmetric matrix of the 3-vector ``v``."""
    x, y, z = float(v[0]), float(v[1]), float(v[2])
    return np.array([[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]], dtype=np.float64)


def _vee3(m: FloatArray) -> FloatArray:
    """Return the 3-vector whose skew-symmetric matrix is the antisymmetric part of ``m``."""
    return np.array([m[2, 1], m[0, 2], m[1, 0]], dtype=np.float64)


def _validate_so3(r_mat: FloatArray, name: str) -> float:
    """Validate that ``r_mat`` is a proper rotation and return its orthogonality error."""
    ortho_err = float(np.linalg.norm(r_mat.T @ r_mat - np.eye(3), ord="fro"))
    _require(ortho_err < _ORTHO_TOL, f"{name} not orthonormal: {ortho_err}")
    _require(abs(float(np.linalg.det(r_mat)) - 1.0) < _ORTHO_TOL, f"{name} det != +1")
    return ortho_err


def _validate_se3(x_mat: Any, name: str) -> FloatArray:
    """Validate that ``x_mat`` is a homogeneous SE(3) transform and return it."""
    mat = _arr_f64(x_mat, name, (4, 4))
    _validate_so3(mat[:3, :3], f"{name}[:3,:3]")
    _require(
        float(np.linalg.norm(mat[3, :] - np.array([0.0, 0.0, 0.0, 1.0]), ord=np.inf)) < 1.0e-12,
        f"{name} bottom row must be [0, 0, 0, 1]",
    )
    return mat


def _exp_so3(phi: FloatArray) -> FloatArray:
    """Return the SO(3) exponential of the rotation vector ``phi``."""
    theta, skew = float(np.linalg.norm(phi)), _hat3(phi)
    if theta < _SMALL_RAD:
        t2 = theta * theta
        c1, c2 = 1.0 - t2 / 6.0 + t2 * t2 / 120.0, 0.5 - t2 / 24.0 + t2 * t2 / 720.0
    else:
        c1, c2 = math.sin(theta) / theta, (1.0 - math.cos(theta)) / (theta * theta)
    return np.eye(3, dtype=np.float64) + c1 * skew + c2 * (skew @ skew)


def _log_so3(r_mat: FloatArray) -> FloatArray:
    """Return the SO(3) logarithm of the rotation ``r_mat`` as a rotation vector."""
    theta = math.acos(max(-1.0, min(1.0, 0.5 * (float(np.trace(r_mat)) - 1.0))))
    if theta < _SMALL_RAD:
        t2 = theta * theta
        return 0.5 * (1.0 + t2 / 6.0 + 7.0 * t2 * t2 / 360.0) * _vee3(r_mat - r_mat.T)
    if math.pi - theta < 1.0e-5:
        idx = int(np.argmax(np.diag(r_mat)))
        col = r_mat[:, idx].copy()
        col[idx] += 1.0
        return theta * (col / float(np.linalg.norm(col)))
    return (theta / (2.0 * math.sin(theta))) * _vee3(r_mat - r_mat.T)


def unit_quat_to_so3(q_wxyz: Any) -> FloatArray:
    """Convert scalar-first unit quaternion [w, x, y, z] to SO(3) rotation matrix."""
    q = _arr_f64(q_wxyz, "q_wxyz", (4,))
    norm_q = float(np.linalg.norm(q))
    _require(abs(norm_q - 1.0) < _ORTHO_TOL, f"quaternion norm must be 1, got {norm_q}")
    w, x, y, z = (float(c) for c in (q / norm_q))
    r_mat = np.array(
        [
            [1.0 - 2.0 * (y * y + z * z), 2.0 * (x * y - w * z), 2.0 * (x * z + w * y)],
            [2.0 * (x * y + w * z), 1.0 - 2.0 * (x * x + z * z), 2.0 * (y * z - w * x)],
            [2.0 * (x * z - w * y), 2.0 * (y * z + w * x), 1.0 - 2.0 * (x * x + y * y)],
        ],
        dtype=np.float64,
    )
    _validate_so3(r_mat, "R(q)")
    return _freeze(r_mat)


def so3_right_jacobian(phi_rad: Any) -> FloatArray:
    """Compute analytical SO(3) right Jacobian J_r(phi)."""
    phi = _arr_f64(phi_rad, "phi_rad", (3,))
    theta, skew = float(np.linalg.norm(phi)), _hat3(phi)
    t2 = theta * theta
    if theta < _SMALL_RAD:
        c1, c2 = 0.5 - t2 / 24.0 + t2 * t2 / 720.0, 1.0 / 6.0 - t2 / 120.0 + t2 * t2 / 5040.0
    else:
        c1, c2 = (1.0 - math.cos(theta)) / t2, (theta - math.sin(theta)) / (t2 * theta)
    return _freeze(np.eye(3, dtype=np.float64) - c1 * skew + c2 * (skew @ skew))


def so3_right_jacobian_inv(phi_rad: Any) -> FloatArray:
    """Compute analytical inverse SO(3) right Jacobian J_r^{-1}(phi)."""
    phi = _arr_f64(phi_rad, "phi_rad", (3,))
    theta = float(np.linalg.norm(phi))
    _require(theta < _MAX_JR_INV_RAD, f"||phi||_2={theta} exceeds 2*pi-1e-3")
    skew = _hat3(phi)
    if theta < _SMALL_RAD:
        t2 = theta * theta
        c2 = 1.0 / 12.0 + t2 / 720.0 + (t2 * t2) / 30240.0
    else:
        c2 = 1.0 / (theta * theta) - (1.0 + math.cos(theta)) / (2.0 * theta * math.sin(theta))
    return _freeze(np.eye(3, dtype=np.float64) + 0.5 * skew + c2 * (skew @ skew))


def exp_se3(xi_ang_first: Any) -> FloatArray:
    """Compute SE(3) exponential map for angular-first twist [omega; v]."""
    xi = _arr_f64(xi_ang_first, "xi_ang_first", (6,))
    x_mat = np.eye(4, dtype=np.float64)
    x_mat[:3, :3] = _exp_so3(xi[:3])
    x_mat[:3, 3] = np.asarray(so3_right_jacobian(-xi[:3]), dtype=np.float64) @ xi[3:]
    _validate_se3(x_mat, "exp_se3")
    return _freeze(x_mat)


def log_se3(x_mat: Any) -> FloatArray:
    """Compute SE(3) logarithm map returning angular-first twist [omega; v]."""
    mat = _validate_se3(x_mat, "x_mat")
    omega = _log_so3(mat[:3, :3])
    v_lin = np.asarray(so3_right_jacobian_inv(-omega), dtype=np.float64) @ mat[:3, 3]
    return _freeze(np.concatenate([omega, v_lin]))


def _se3_q_left(phi: FloatArray, rho: FloatArray) -> FloatArray:
    """Return the SE(3) left-trivialized second-order coupling block Q(phi, rho)."""
    theta, sp, sr = float(np.linalg.norm(phi)), _hat3(phi), _hat3(rho)
    sp2 = sp @ sp
    t1 = sp @ sr + sr @ sp + sp @ sr @ sp
    t2_mat = sp2 @ sr + sr @ sp2 - 3.0 * (sp @ sr @ sp)
    t3 = sp @ sr @ sp2 + sp2 @ sr @ sp
    t2 = theta * theta
    if theta < _SMALL_RAD:
        c1 = 1.0 / 6.0 - t2 / 120.0 + t2 * t2 / 5040.0
        c2 = 1.0 / 24.0 - t2 / 720.0 + t2 * t2 / 40320.0
        c3 = 1.0 / 120.0 - t2 / 2520.0 + t2 * t2 / 120960.0
    else:
        s_t, c_t = math.sin(theta), math.cos(theta)
        c1, c2 = (theta - s_t) / (t2 * theta), (t2 + 2.0 * c_t - 2.0) / (2.0 * t2 * t2)
        c3 = (2.0 * theta - 3.0 * s_t + theta * c_t) / (2.0 * t2 * t2 * theta)
    return 0.5 * sr + c1 * t1 + c2 * t2_mat + c3 * t3


def se3_retraction_step_jacobians(x_k: Any, xi_k: Any, *, dt_s: float) -> StepJacobianReport:
    """Compute exact SE(3) discrete retraction step and right-trivialized Jacobians."""
    x_mat, xi, dt = (
        _validate_se3(x_k, "x_k"),
        _arr_f64(xi_k, "xi_k", (6,)),
        _scalar_f64(dt_s, "dt_s", strictly_pos=True),
    )
    psi = dt * xi
    x_next = x_mat @ np.asarray(exp_se3(psi), dtype=np.float64)
    ortho_err = _validate_so3(x_next[:3, :3], "x_next[:3,:3]")
    g_inv = np.asarray(exp_se3(-psi), dtype=np.float64)
    f_state = np.zeros((6, 6), dtype=np.float64)
    f_state[:3, :3], f_state[3:, 3:] = g_inv[:3, :3], g_inv[:3, :3]
    f_state[3:, :3] = _hat3(g_inv[:3, 3]) @ g_inv[:3, :3]
    _require(abs(float(np.linalg.det(f_state)) - 1.0) < _ORTHO_TOL, "det(F_X) != 1")
    jr_so3 = np.asarray(so3_right_jacobian(psi[:3]), dtype=np.float64)
    jr_se3 = np.zeros((6, 6), dtype=np.float64)
    jr_se3[:3, :3], jr_se3[3:, 3:] = jr_so3, jr_so3
    jr_se3[3:, :3] = _se3_q_left(-psi[:3], -psi[3:])
    return StepJacobianReport(_freeze(x_next), _freeze(f_state), _freeze(dt * jr_se3), ortho_err)


def _validate_spd_seq(m_arr: FloatArray) -> tuple[float, float]:
    """Validate an SPD metric sequence and return its extreme eigenvalues."""
    alpha_min, alpha_max = math.inf, 0.0
    for k in range(m_arr.shape[0]):
        mk = m_arr[k]
        _require(float(np.linalg.norm(mk - mk.T, ord="fro")) < 1.0e-11, f"m_seq[{k}] not symmetric")
        eigs = np.linalg.eigvalsh(0.5 * (mk + mk.T))
        _require(float(eigs[0]) > 1.0e-12, f"m_seq[{k}] not SPD: {float(eigs[0])}")
        alpha_min, alpha_max = min(alpha_min, float(eigs[0])), max(alpha_max, float(eigs[-1]))
    return alpha_min, alpha_max


def verify_tangent_contraction_metric(
    a_seq: Any, m_seq: Any, m_dot_seq: Any, *, rate_lambda: float
) -> ContractionCertificate:
    """Verify differential contraction LMI along a trivialized tangent trajectory."""
    lam = _scalar_f64(rate_lambda, "rate_lambda")
    a_arr = _arr_f64(a_seq, "a_seq", None)
    _require(
        a_arr.ndim == 3 and a_arr.shape[0] >= 1 and a_arr.shape[1] == a_arr.shape[2] >= 1,
        "a_seq must be (T, n, n)",
    )
    m_arr, mdot_arr = (
        _arr_f64(m_seq, "m_seq", a_arr.shape),
        _arr_f64(m_dot_seq, "m_dot_seq", a_arr.shape),
    )
    alpha_min, alpha_max = _validate_spd_seq(m_arr)
    max_lmi_eig = -math.inf
    for k in range(a_arr.shape[0]):
        ms = 0.5 * (m_arr[k] + m_arr[k].T)
        lmi = 0.5 * (mdot_arr[k] + mdot_arr[k].T) + ms @ a_arr[k] + a_arr[k].T @ ms + 2.0 * lam * ms
        max_lmi_eig = max(max_lmi_eig, float(np.linalg.eigvalsh(0.5 * (lmi + lmi.T))[-1]))
    return ContractionCertificate(
        bool(max_lmi_eig <= 1.0e-12),
        lam,
        alpha_min,
        alpha_max,
        math.sqrt(alpha_max / alpha_min),
        max_lmi_eig,
    )


def verify_stm_contraction_bound(
    *, a_seq: Any, m_seq: Any, dt_s: float, rate_lambda: float, delta_x0: Any
) -> StmContractionBoundReport:
    """Verify empirical STM tangent contraction and Euclidean overshoot bounds."""
    dt, lam = _scalar_f64(dt_s, "dt_s", strictly_pos=True), _scalar_f64(rate_lambda, "rate_lambda")
    a_arr = _arr_f64(a_seq, "a_seq", None)
    _require(
        a_arr.ndim == 3 and a_arr.shape[0] >= 1 and a_arr.shape[1] == a_arr.shape[2] >= 1,
        "a_seq must be (T, n, n)",
    )
    n_steps, n_dim, _ = a_arr.shape
    m_arr, dx0 = _arr_f64(m_seq, "m_seq", a_arr.shape), _arr_f64(delta_x0, "delta_x0", (n_dim,))
    alpha_min, alpha_max = _validate_spd_seq(m_arr)
    kappa = math.sqrt(alpha_max / alpha_min)
    m0 = 0.5 * (m_arr[0] + m_arr[0].T)
    norm_m0, norm_euc0 = math.sqrt(float(dx0 @ m0 @ dx0)), float(np.linalg.norm(dx0))
    phi, max_slack, all_ok = np.eye(n_dim, dtype=np.float64), -math.inf, True
    for k in range(n_steps):
        dx_k, mk = phi @ dx0, 0.5 * (m_arr[k] + m_arr[k].T)
        decay = math.exp(-lam * k * dt)
        m_slack = math.sqrt(max(0.0, float(dx_k @ mk @ dx_k))) - norm_m0 * decay
        e_slack = float(np.linalg.norm(dx_k)) - kappa * norm_euc0 * decay
        max_slack = max(max_slack, m_slack)
        if m_slack > 1.0e-9 or e_slack > 1.0e-9:
            all_ok = False
        if k + 1 < n_steps:
            phi = np.asarray(expm(a_arr[k] * dt), dtype=np.float64) @ phi
    return StmContractionBoundReport(all_ok, max_slack, _freeze(phi))
