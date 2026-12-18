"""Failing-first TDD suite for AffineDrift#5186 SE(3) step-Jacobian & contraction slice."""

from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
import pytest

from src.affine_control.se3_contraction_step_jacobian_5186 import (
    LieContractionContractError,
    exp_se3,
    log_se3,
    se3_retraction_step_jacobians,
    so3_right_jacobian,
    so3_right_jacobian_inv,
    unit_quat_to_so3,
    verify_stm_contraction_bound,
    verify_tangent_contraction_metric,
)

pytestmark = pytest.mark.unit

SRC_FILE = (
    Path(__file__).resolve().parents[1]
    / "src"
    / "affine_control"
    / "se3_contraction_step_jacobian_5186.py"
)


@pytest.mark.parametrize(
    "phi",
    [
        np.array([0.0, 0.0, 0.0], dtype=np.float64),
        np.array([1.2e-7, -2.5e-7, 0.8e-7], dtype=np.float64),
        np.array([0.45, -0.72, 0.91], dtype=np.float64),
    ],
)
def test_ac01_so3_right_jacobian_inverse_and_fd(phi: np.ndarray) -> None:
    jr = so3_right_jacobian(phi)
    jr_inv = so3_right_jacobian_inv(phi)
    assert jr.shape == (3, 3) and jr_inv.shape == (3, 3)
    assert np.linalg.norm(jr @ jr_inv - np.eye(3), ord="fro") <= 1e-12

    eps = 1.0e-7
    xi0 = np.concatenate([phi, np.zeros(3)])
    g0 = exp_se3(xi0)
    jr_fd = np.zeros((3, 3), dtype=np.float64)
    for j in range(3):
        dphi = np.zeros(3, dtype=np.float64)
        dphi[j] = eps
        gp = exp_se3(np.concatenate([phi + dphi, np.zeros(3)]))
        gm = exp_se3(np.concatenate([phi - dphi, np.zeros(3)]))
        diff_p = log_se3(np.linalg.solve(g0, gp))[:3]
        diff_m = log_se3(np.linalg.solve(g0, gm))[:3]
        jr_fd[:, j] = (diff_p - diff_m) / (2.0 * eps)
    assert np.allclose(jr, jr_fd, rtol=0.0, atol=1e-8)


def test_ac02_ac05_se3_step_jacobians_and_quaternion_double_cover() -> None:
    q_raw = np.array([0.82, -0.31, 0.27, 0.3987480407475377], dtype=np.float64)
    q_unit = q_raw / np.linalg.norm(q_raw)
    r_pos = unit_quat_to_so3(q_unit)
    r_neg = unit_quat_to_so3(-q_unit)
    assert np.linalg.norm(r_pos - r_neg, ord="fro") <= 1e-15
    assert np.linalg.norm(r_pos.T @ r_pos - np.eye(3), ord="fro") < 1e-12

    x_k = np.eye(4, dtype=np.float64)
    x_k[:3, :3] = r_pos
    x_k[:3, 3] = np.array([0.35, -0.20, 0.75], dtype=np.float64)
    xi_k = np.array([1.4, -0.9, 0.6, 2.1, -0.5, 0.8], dtype=np.float64)
    dt_s = 0.02

    rep = se3_retraction_step_jacobians(x_k, xi_k, dt_s=dt_s)
    assert np.linalg.norm(rep.x_next[:3, :3].T @ rep.x_next[:3, :3] - np.eye(3), ord="fro") < 1e-12

    eps = 1.0e-7
    fx_fd = np.zeros((6, 6), dtype=np.float64)
    fxi_fd = np.zeros((6, 6), dtype=np.float64)
    x_next_inv = np.linalg.inv(rep.x_next)
    for j in range(6):
        e_j = np.zeros(6, dtype=np.float64)
        e_j[j] = eps
        xp = (x_k @ exp_se3(e_j)) @ exp_se3(dt_s * xi_k)
        xm = (x_k @ exp_se3(-e_j)) @ exp_se3(dt_s * xi_k)
        fx_fd[:, j] = (log_se3(x_next_inv @ xp) - log_se3(x_next_inv @ xm)) / (2.0 * eps)

        up = x_k @ exp_se3(dt_s * (xi_k + e_j))
        um = x_k @ exp_se3(dt_s * (xi_k - e_j))
        fxi_fd[:, j] = (log_se3(x_next_inv @ up) - log_se3(x_next_inv @ um)) / (2.0 * eps)

    assert np.allclose(rep.f_state, fx_fd, rtol=0.0, atol=1e-7)
    assert np.allclose(rep.f_twist, fxi_fd, rtol=0.0, atol=1e-7)


def test_ac03_ac04_contraction_metric_certificate_and_stm_decay() -> None:
    # Damped 6D tangent error dynamics: d/dt delta_xi = A delta_xi
    a_mat = np.array(
        [
            [-1.8, 0.9, 0.0, 0.0, 0.0, 0.0],
            [-0.9, -1.8, 0.4, 0.0, 0.0, 0.0],
            [0.0, -0.4, -2.1, 0.0, 0.0, 0.0],
            [0.0, 0.0, 0.0, -1.5, 0.3, 0.0],
            [0.0, 0.0, 0.0, -0.3, -1.6, 0.2],
            [0.0, 0.0, 0.0, 0.0, -0.2, -1.9],
        ],
        dtype=np.float64,
    )
    theta = np.diag([2.0, 2.0, 2.0, 1.2, 1.2, 1.2]).astype(np.float64)
    n_steps = 25
    dt_s = 0.02
    a_seq = np.broadcast_to(a_mat, (n_steps, 6, 6)).copy()
    m_seq = np.broadcast_to(theta, (n_steps, 6, 6)).copy()
    mdot_seq = np.zeros_like(m_seq)

    cert = verify_tangent_contraction_metric(a_seq, m_seq, mdot_seq, rate_lambda=1.2)
    assert cert.certified is True
    assert cert.max_lmi_eig <= 1e-12
    assert np.isclose(cert.overshoot_kappa, np.sqrt(2.0 / 1.2), rtol=0.0, atol=1e-12)

    bound = verify_stm_contraction_bound(
        a_seq=a_seq,
        m_seq=m_seq,
        dt_s=dt_s,
        rate_lambda=1.2,
        delta_x0=np.array([0.4, -0.3, 0.25, -0.5, 0.2, 0.35], dtype=np.float64),
    )
    assert bound.all_steps_within_bound is True
    assert bound.max_metric_slack <= 1e-9


def test_ac06_fail_closed_dbc_and_python_o_ast_safety() -> None:
    bad_r = np.eye(4, dtype=np.float64)
    bad_r[0, 0] = -1.0  # det = -1 reflection
    with pytest.raises(LieContractionContractError):
        se3_retraction_step_jacobians(bad_r, np.zeros(6), dt_s=0.01)

    with pytest.raises(LieContractionContractError):
        unit_quat_to_so3(np.array([1.0, 0.2, 0.0, 0.0], dtype=np.float64))

    with pytest.raises(LieContractionContractError):
        so3_right_jacobian(np.array([True, 0.0, 0.0], dtype=object))  # type: ignore[arg-type]

    with pytest.raises(LieContractionContractError):
        verify_tangent_contraction_metric(
            np.zeros((2, 3, 3)),
            np.broadcast_to(-np.eye(3), (2, 3, 3)),
            np.zeros((2, 3, 3)),
            rate_lambda=0.5,
        )

    tree = ast.parse(SRC_FILE.read_text(encoding="utf-8"))
    assert not [n for n in ast.walk(tree) if isinstance(n, ast.Assert)]
    prints = [
        n
        for n in ast.walk(tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print"
    ]
    assert not prints


def test_huge_python_integers_raise_the_contract_error() -> None:
    """A beyond-float integer is a contract violation, not a raw OverflowError."""
    with pytest.raises(LieContractionContractError, match="dt_s"):
        se3_retraction_step_jacobians(np.eye(4), np.zeros(6), dt_s=10**400)
    with pytest.raises(LieContractionContractError, match="phi_rad"):
        so3_right_jacobian([10**400, 0, 0])


def test_quaternion_conversion_reuses_the_so3_representations_module() -> None:
    """The quaternion map lives in ``so3_representations`` (DRY, same package).

    SE(3) exp/log and the right Jacobian stay local: ``src.tools`` holds the other
    copies, and ``scripts/check_dependency_boundaries.py`` forbids
    ``src.affine_control`` from importing it.
    """
    tree = ast.parse(SRC_FILE.read_text(encoding="utf-8"))
    imported = {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
    }
    assert "quat_to_rotmat" in imported
    assert "2.0 * (x * y - w * z)" not in SRC_FILE.read_text(encoding="utf-8")
