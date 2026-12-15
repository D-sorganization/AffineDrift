"""Failing-first contract tests for the strict rotation kernel (#5408, slice 1).

Covers REQ-5408-01/02 (unit quaternion, SO(3)), ENS-5408-01 (gimbal-lock guard) and
INV-5408-01 (active/passive transpose lock) from the band-2 clean-room TDD spec.
Deterministic: no RNG, no mocks, analytic fixtures only.
"""

from __future__ import annotations

import math
import subprocess
import sys

import numpy as np
import pytest

from src.affine_control.so3_representations import (
    GimbalLockError,
    quat_multiply,
    quat_to_rotmat,
    rotmat_to_quat,
    rotmat_to_zyx,
    validate_so3,
    validate_unit_quat,
    zyx_to_rotmat,
)

TOL = 1e-12


def _q_axis_angle(axis: list[float], theta: float) -> np.ndarray:
    u = np.asarray(axis, dtype=np.float64) / np.linalg.norm(axis)
    return np.array([math.cos(0.5 * theta), *(math.sin(0.5 * theta) * u)], dtype=np.float64)


# Test 1: DbC fail-closed rejection of |q| != 1, det(R) = -1 reflection, bool, and NaN
def test_dbc_rejects_non_unit_reflection_bool_and_nonfinite() -> None:
    with pytest.raises(ValueError):
        validate_unit_quat(np.array([1.0, 0.0, 0.0, 1e-5], dtype=np.float64))
    with pytest.raises(ValueError):
        validate_unit_quat(np.array([True, False, False, False]))
    with pytest.raises(ValueError):
        validate_so3(np.diag([1.0, 1.0, -1.0]))  # reflection det == -1
    with pytest.raises(ValueError):
        validate_so3(np.array([[1.0, np.nan, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]))


# Test 2: quat <-> SO(3) <-> Cardan Z-Y'-X'' round-trip parity and unit-norm preservation
def test_quat_so3_euler_roundtrip_parity() -> None:
    psi, theta, phi = 0.65, -0.42, 0.31
    R_eul = zyx_to_rotmat(psi, theta, phi, convention="active")
    assert float(np.linalg.norm(R_eul.T @ R_eul - np.eye(3), ord="fro")) <= TOL
    assert abs(float(np.linalg.det(R_eul)) - 1.0) <= TOL
    q = rotmat_to_quat(R_eul)
    assert abs(float(np.linalg.norm(q)) - 1.0) <= TOL
    R_q = quat_to_rotmat(q, convention="active")
    assert float(np.linalg.norm(R_q - R_eul, ord="fro")) <= TOL
    (psi_rt, theta_rt, phi_rt), is_sing = rotmat_to_zyx(R_q, strict=True)
    assert is_sing is False
    np.testing.assert_allclose([psi_rt, theta_rt, phi_rt], [psi, theta, phi], atol=TOL)


# Test 3: Double-cover q == -q equivalence and Hamilton product homomorphism
def test_double_cover_antipodal_equivalence_and_homomorphism() -> None:
    q1 = _q_axis_angle([0.2, -0.5, 0.8], 1.15)
    q2 = _q_axis_angle([-0.4, 0.9, 0.1], 2.25)
    assert float(np.linalg.norm(quat_to_rotmat(-q1) - quat_to_rotmat(q1), ord="fro")) <= 1e-15
    q12 = quat_multiply(q1, q2)
    assert abs(float(np.linalg.norm(q12)) - 1.0) <= TOL
    R_prod = quat_to_rotmat(q12, convention="active")
    assert (
        float(np.linalg.norm(R_prod - (quat_to_rotmat(q1) @ quat_to_rotmat(q2)), ord="fro")) <= TOL
    )


# Test 4: Gimbal-lock singularity rejection near +/-90 deg pitch
@pytest.mark.parametrize("pitch_sign", [+1.0, -1.0])
def test_gimbal_lock_singularity_rejection_near_pm_90_deg(pitch_sign: float) -> None:
    R_sing = zyx_to_rotmat(0.7, pitch_sign * (0.5 * math.pi - 1e-9), 0.25)
    with pytest.raises(GimbalLockError):
        rotmat_to_zyx(R_sing, gimbal_tol=1e-7, strict=True)
    (psi_g, theta_g, phi_g), is_sing = rotmat_to_zyx(R_sing, gimbal_tol=1e-7, strict=False)
    assert is_sing is True
    assert abs(phi_g) <= 1e-14
    assert float(np.linalg.norm(zyx_to_rotmat(psi_g, theta_g, phi_g) - R_sing, ord="fro")) <= 1e-8


# Test 6 (audit #6111): exact poles recover psi-phi at +pi/2 and psi+phi at -pi/2
@pytest.mark.parametrize(("pitch_sign", "expected"), [(1.0, 0.45), (-1.0, 0.95)])
def test_exact_gimbal_lock_poles_closed_form(pitch_sign: float, expected: float) -> None:
    R_pole = zyx_to_rotmat(0.70, pitch_sign * 0.5 * math.pi, 0.25)
    with pytest.raises(GimbalLockError):
        rotmat_to_zyx(R_pole, gimbal_tol=1e-7, strict=True)
    (psi_g, theta_g, phi_g), is_sing = rotmat_to_zyx(R_pole, gimbal_tol=1e-7, strict=False)
    assert is_sing is True
    assert phi_g == 0.0
    assert math.isclose(theta_g, pitch_sign * 0.5 * math.pi, abs_tol=1e-15)
    assert math.isclose(psi_g, expected, abs_tol=1e-14)
    np.testing.assert_allclose(zyx_to_rotmat(psi_g, theta_g, phi_g), R_pole, atol=1e-14)


@pytest.mark.parametrize("bad_tol", [0.0, -1e-7, float("nan"), float("inf"), True, 1.0, 2.0])
def test_dbc_rejects_invalid_gimbal_tol(bad_tol: object) -> None:
    with pytest.raises((ValueError, TypeError)):
        rotmat_to_zyx(np.eye(3), gimbal_tol=bad_tol)  # type: ignore[arg-type]


@pytest.mark.parametrize("bad_strict", ["yes", 1, None, np.bool_(True)])
def test_dbc_rejects_non_bool_strict(bad_strict: object) -> None:
    with pytest.raises((ValueError, TypeError)):
        rotmat_to_zyx(np.eye(3), strict=bad_strict)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "bad_quat",
    [
        np.zeros(4),
        np.array([1.0, np.inf, 0.0, 0.0]),
        np.array([1.0 + 0.0j, 0.0, 0.0, 0.0]),
        np.ones((4, 1)),
    ],
)
def test_dbc_rejects_zero_inf_complex_wrong_shape_quat(bad_quat: np.ndarray) -> None:
    with pytest.raises((ValueError, TypeError)):
        validate_unit_quat(bad_quat)


@pytest.mark.parametrize("bad_conv", ["ACTIVE", "body", "extrinsic", "", None])
def test_dbc_rejects_unknown_convention(bad_conv: object) -> None:
    q_id = np.array([1.0, 0.0, 0.0, 0.0])
    with pytest.raises((ValueError, TypeError)):
        quat_to_rotmat(q_id, convention=bad_conv)  # type: ignore[arg-type]
    with pytest.raises((ValueError, TypeError)):
        zyx_to_rotmat(0.1, 0.2, 0.3, convention=bad_conv)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "q_pi",
    [
        np.array([1.0, 0.0, 0.0, 0.0]),
        np.array([0.0, 1.0, 0.0, 0.0]),
        np.array([0.0, 0.0, 1.0, 0.0]),
        np.array([0.0, 0.0, 0.0, 1.0]),
        np.array([0.0, 1.0, 1.0, 1.0]) / math.sqrt(3.0),
    ],
)
def test_shepperd_pi_pivots_roundtrip(q_pi: np.ndarray) -> None:
    R = quat_to_rotmat(q_pi, convention="active")
    q_rec = rotmat_to_quat(R)
    validate_unit_quat(q_rec)
    np.testing.assert_allclose(quat_to_rotmat(q_rec), R, atol=TOL)
    assert min(np.linalg.norm(q_rec - q_pi), np.linalg.norm(q_rec + q_pi)) <= TOL


def test_rotmat_to_quat_canonical_nonnegative_scalar() -> None:
    q_neg_w = np.array([math.cos(0.75 * math.pi), math.sin(0.75 * math.pi), 0.0, 0.0])
    q_rec = rotmat_to_quat(quat_to_rotmat(q_neg_w))
    validate_unit_quat(q_rec)
    assert q_rec[0] >= 0.0
    assert min(np.linalg.norm(q_rec - q_neg_w), np.linalg.norm(q_rec + q_neg_w)) <= TOL


def test_validate_returns_copy_not_input_alias() -> None:
    source = np.eye(3)
    validated = validate_so3(source)
    validated[0, 0] = 9.0
    assert source[0, 0] == 1.0


def test_postcondition_survives_python_O() -> None:
    code = (
        "import numpy as np; from src.affine_control.so3_representations import _assert_so3;"
        "_assert_so3(np.diag([2.0, 1.0, 1.0]))"
    )
    proc = subprocess.run(
        [sys.executable, "-O", "-c", code], capture_output=True, text=True, timeout=60, check=False
    )
    assert proc.returncode != 0
    assert "AssertionError" in proc.stderr


# Test 5: Active vs. passive sign convention exact transpose parity
def test_active_vs_passive_sign_convention_parity() -> None:
    q = _q_axis_angle([0.0, 0.0, 1.0], 0.5)
    R_act = quat_to_rotmat(q, convention="active")
    R_pas = quat_to_rotmat(q, convention="passive")
    assert float(np.linalg.norm(R_pas - R_act.T, ord="fro")) <= 1e-15
    assert (
        float(np.linalg.norm(zyx_to_rotmat(0.5, 0.0, 0.0, convention="passive") - R_pas, ord="fro"))
        <= TOL
    )
