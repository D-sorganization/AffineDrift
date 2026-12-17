"""Failing-first offline TDD & DbC suite for SE(3) forced variational dynamics (#5186)."""

from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
import pytest
from scipy.linalg import expm

import src.tools.se3_forced_variational_5186 as fv
from src.tools.code_quality import check_file
from src.tools.se3_variational import adjoint_se3, exp_se3, hat_se3, log_se3


def _skew_any(v: np.ndarray) -> np.ndarray:
    z = np.zeros((), dtype=v.dtype)
    return np.array([[z, -v[2], v[1]], [v[2], z, -v[0]], [-v[1], v[0], z]], dtype=v.dtype)


def _ad_any(xi: np.ndarray) -> np.ndarray:
    w_hat = _skew_any(xi[:3])
    return np.block([[w_hat, np.zeros((3, 3), dtype=xi.dtype)], [_skew_any(xi[3:]), w_hat]])


def test_coadjoint_jacobian_and_forced_a12_complex_step() -> None:
    i_b = np.diag([0.12, 0.25, 0.31, 1.8, 1.8, 1.8]).astype(np.float64)
    xi = np.array([0.7, -1.1, 0.4, 1.3, -0.5, 0.9], dtype=np.float64)
    b_mat = np.eye(6, dtype=np.float64)[:, :4]
    d_coad = fv.coadjoint_momentum_jacobian(i_b, xi)
    a12_l, b12_l = fv.forced_se3_variational_matrices(i_b, xi, b_mat)

    h = 1e-30
    d_cs = np.zeros((6, 6), dtype=np.float64)
    for j in range(6):
        xi_c = xi.astype(np.complex128)
        xi_c[j] += 1j * h
        f_c = _ad_any(xi_c).T @ (i_b @ xi_c)  # holomorphic transpose (.T, not .conj().T)
        d_cs[:, j] = np.imag(f_c) / h

    np.testing.assert_allclose(d_coad, d_cs, atol=1e-13, rtol=0.0)
    np.testing.assert_allclose(a12_l[6:, 6:], np.linalg.solve(i_b, d_cs), atol=1e-13)
    np.testing.assert_allclose(b12_l[:6, :], 0.0, atol=1e-15)
    np.testing.assert_allclose(b12_l[6:, :], np.linalg.solve(i_b, b_mat), atol=1e-14)


def test_12d_left_right_forced_variational_duhamel_covariance() -> None:
    i_b = np.diag([0.18, 0.24, 0.30, 1.4, 1.4, 1.4]).astype(np.float64)
    b_mat = np.eye(6, dtype=np.float64)
    x0 = exp_se3(np.array([0.3, -0.2, 0.5, 0.4, -0.1, 0.2], dtype=np.float64))
    xi0 = np.array([0.6, -0.4, 0.8, 0.5, 0.2, -0.3], dtype=np.float64)
    dz_l0 = np.array([0.02, -0.01, 0.03, 0.04, -0.02, 0.01, -0.03, 0.02, 0.01, 0.05, -0.01, 0.02])

    def u_fn(t: float) -> np.ndarray:
        return np.array(
            [0.15 * np.cos(3 * t), -0.1 * np.sin(2 * t), 0.08, 0.4 * np.sin(t), -0.2, 0.25]
        )

    def du_fn(t: float) -> np.ndarray:
        return np.array([0.05, -0.04, 0.03, 0.1, -0.08, 0.06], dtype=np.float64) * np.cos(4 * t)

    xi_dot0 = fv.euler_poincare_se3_accel(i_b, xi0, b_mat, u_fn(0.0))
    t_lr0, _, _ = fv.se3_phase_trivialization_map(x0, xi0, xi_dot0)
    naive_blk = np.block([[adjoint_se3(x0), np.zeros((6, 6))], [np.zeros((6, 6)), adjoint_se3(x0)]])
    assert np.linalg.norm(t_lr0 - naive_blk, ord="fro") > 0.1

    dt, n_steps, eps = 1e-3, 200, 1e-6
    x_nom, xi_nom = x0.copy(), xi0.copy()
    x_p, xi_p = x0 @ exp_se3(eps * dz_l0[:6]), xi0 + eps * dz_l0[6:]
    x_m, xi_m = x0 @ exp_se3(-eps * dz_l0[:6]), xi0 - eps * dz_l0[6:]
    dz_l, dz_r = dz_l0.copy(), t_lr0 @ dz_l0

    def _proj_se3(x: np.ndarray) -> np.ndarray:
        u_svd, _, vt_svd = np.linalg.svd(x[:3, :3])
        out = np.eye(4, dtype=np.float64)
        out[:3, :3] = u_svd @ vt_svd
        out[:3, 3] = x[:3, 3]
        return out

    def _rhs(
        t: float, x: np.ndarray, xi: np.ndarray, dzl: np.ndarray, dzr: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        u, du = u_fn(t), du_fn(t)
        xid = fv.euler_poincare_se3_accel(i_b, xi, b_mat, u)
        al, bl = fv.forced_se3_variational_matrices(i_b, xi, b_mat)
        ar, br = fv.transform_forced_se3_variational(al, bl, _proj_se3(x), xi, xid)
        return x @ hat_se3(xi), xid, al @ dzl + bl @ du, ar @ dzr + br @ du

    def _rhs_nl(
        t: float, x: np.ndarray, xi: np.ndarray, sgn: float
    ) -> tuple[np.ndarray, np.ndarray]:
        u_pert = u_fn(t) + sgn * eps * du_fn(t)
        return x @ hat_se3(xi), fv.euler_poincare_se3_accel(i_b, xi, b_mat, u_pert)

    def _rk4_lin(t: float, x: np.ndarray, xi: np.ndarray, dzl: np.ndarray, dzr: np.ndarray) -> None:
        k1 = _rhs(t, x, xi, dzl, dzr)
        k2 = _rhs(
            t + 0.5 * dt,
            x + 0.5 * dt * k1[0],
            xi + 0.5 * dt * k1[1],
            dzl + 0.5 * dt * k1[2],
            dzr + 0.5 * dt * k1[3],
        )
        k3 = _rhs(
            t + 0.5 * dt,
            x + 0.5 * dt * k2[0],
            xi + 0.5 * dt * k2[1],
            dzl + 0.5 * dt * k2[2],
            dzr + 0.5 * dt * k2[3],
        )
        k4 = _rhs(t + dt, x + dt * k3[0], xi + dt * k3[1], dzl + dt * k3[2], dzr + dt * k3[3])
        for arr, a, b, c, d in zip((x, xi, dzl, dzr), k1, k2, k3, k4, strict=True):
            arr += (dt / 6.0) * (a + 2 * b + 2 * c + d)

    for k in range(n_steps):
        tk = k * dt
        _rk4_lin(tk, x_nom, xi_nom, dz_l, dz_r)
        for sgn, (xp, xip) in ((1.0, (x_p, xi_p)), (-1.0, (x_m, xi_m))):
            p1 = _rhs_nl(tk, xp, xip, sgn)
            p2 = _rhs_nl(tk + 0.5 * dt, xp + 0.5 * dt * p1[0], xip + 0.5 * dt * p1[1], sgn)
            p3 = _rhs_nl(tk + 0.5 * dt, xp + 0.5 * dt * p2[0], xip + 0.5 * dt * p2[1], sgn)
            p4 = _rhs_nl(tk + dt, xp + dt * p3[0], xip + dt * p3[1], sgn)
            xp += (dt / 6.0) * (p1[0] + 2 * p2[0] + 2 * p3[0] + p4[0])
            xip += (dt / 6.0) * (p1[1] + 2 * p2[1] + 2 * p3[1] + p4[1])

    xid_end = fv.euler_poincare_se3_accel(i_b, xi_nom, b_mat, u_fn(n_steps * dt))
    t_lr_end, _, _ = fv.se3_phase_trivialization_map(x_nom, xi_nom, xid_end)
    np.testing.assert_allclose(dz_r, t_lr_end @ dz_l, atol=1e-10, rtol=0.0)
    deta_fd = (log_se3(np.linalg.solve(x_nom, x_p)) - log_se3(np.linalg.solve(x_nom, x_m))) / (
        2.0 * eps
    )
    np.testing.assert_allclose(dz_l[:6], deta_fd, atol=1e-8)
    np.testing.assert_allclose(dz_l[6:], (xi_p - xi_m) / (2.0 * eps), atol=1e-8)


def test_lie_midpoint_energy_momentum_and_analytic_euler_top() -> None:
    i_rot = np.diag([0.20, 0.20, 0.35]).astype(np.float64)
    i_b = np.block([[i_rot, np.zeros((3, 3))], [np.zeros((3, 3)), 1.5 * np.eye(3)]])
    w10, w30 = 1.2, 2.5
    xi0 = np.array([w10, 0.0, w30, 0.4, -0.25, 0.6], dtype=np.float64)
    fine = fv.rollout_se3_lie_midpoint(np.eye(4, dtype=np.float64), xi0, i_b, dt=1e-3, n_steps=400)
    coarse = fv.rollout_se3_lie_midpoint(
        np.eye(4, dtype=np.float64), xi0, i_b, dt=2e-3, n_steps=200
    )

    assert np.max(np.abs(fine.kinetic_energy - fine.kinetic_energy[0])) <= 1e-13
    casimir = np.linalg.norm(fine.twists_body[:, :3] @ i_rot, axis=1)
    assert np.max(np.abs(casimir - casimir[0])) <= 1e-13
    r_end = fine.poses[-1, :3, :3]
    assert np.linalg.norm(r_end.T @ r_end - np.eye(3), ord="fro") <= 1e-12
    assert abs(float(np.linalg.det(r_end)) - 1.0) <= 1e-12

    t_final = 0.4
    omega_p = ((0.35 - 0.20) / 0.20) * w30
    w_exact = np.array([w10 * np.cos(omega_p * t_final), w10 * np.sin(omega_p * t_final), w30])
    omega_s = (i_rot @ np.array([w10, 0.0, w30])) / 0.20
    r_exact = expm(_skew_any(t_final * omega_s)) @ expm(
        _skew_any(np.array([0.0, 0.0, -t_final * omega_p]))
    )
    np.testing.assert_allclose(fine.twists_body[-1, :3], w_exact, atol=1e-6)
    np.testing.assert_allclose(r_end, r_exact, atol=5e-6)

    mom_err_fine = float(np.linalg.norm(fine.spatial_momentum[-1] - fine.spatial_momentum[0]))
    mom_err_coarse = float(np.linalg.norm(coarse.spatial_momentum[-1] - coarse.spatial_momentum[0]))
    assert mom_err_fine <= 1e-5
    assert (mom_err_coarse / mom_err_fine) >= 3.8


def test_dbc_rejects_invalid_inputs_and_is_python_o_safe() -> None:
    i_b, xi = np.eye(6, dtype=np.float64), np.zeros(6, dtype=np.float64)
    with pytest.raises(fv.ForcedVariationalError):
        fv.coadjoint_momentum_jacobian(np.diag([1.0, 1.0, -0.1, 1.0, 1.0, 1.0]), xi)
    with pytest.raises(fv.ForcedVariationalError):
        fv.coadjoint_momentum_jacobian(i_b, np.ones(6, dtype=bool))  # type: ignore[arg-type]
    with pytest.raises(fv.ForcedVariationalError):
        fv.se3_phase_trivialization_map(np.diag([1.0, 1.0, -1.0, 1.0]), xi, xi)
    with pytest.raises(fv.ForcedVariationalError):
        fv.rollout_se3_lie_midpoint(np.eye(4), xi, i_b, dt=0.0, n_steps=5)

    mod_path = Path(__file__).resolve().parents[1] / "src/tools/se3_forced_variational_5186.py"
    tree = ast.parse(mod_path.read_text(encoding="utf-8"))
    assert not any(isinstance(n, ast.Assert) for n in ast.walk(tree))
    assert not any(
        isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print"
        for n in ast.walk(tree)
    )


def test_code_quality_gate_accepts_the_relocated_module() -> None:
    """Regression for the red "Verify Code Quality" step exposed by the move.

    Once inside ``src/tools`` the module is scanned by
    ``src.tools.code_quality_check``, which requires docstrings on private
    helpers as well; this pins the gate at the new location.
    """
    mod_path = Path(__file__).resolve().parents[1] / "src/tools/se3_forced_variational_5186.py"
    assert check_file(mod_path) == []
