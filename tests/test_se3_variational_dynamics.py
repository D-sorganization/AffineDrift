"""SE(3) trivialized variational dynamics (Refs #5186, slice 2)."""

from __future__ import annotations

import numpy as np
import pytest
from scipy.linalg import expm

from src.affine_control.se3_variational import (
    Q_SERIES_ANGLE,
    ad_se3,
    adjoint_se3,
    barfoot_q,
    exp_se3,
    hat_se3,
    left_jacobian_se3,
    left_jacobian_se3_inverse,
    log_se3,
    right_jacobian_se3,
    right_jacobian_se3_inverse,
    se3_adjoint_time_derivative,
    transform_se3_variational_matrix,
    validate_se3,
    vee_se3,
)

ROUND_TRIP_TOL = 1e-12
ORACLE_TOL = 1e-12


def _twist(rng: np.random.Generator, angle: float) -> np.ndarray:
    axis = rng.normal(size=3)
    return np.r_[angle * axis / np.linalg.norm(axis), rng.normal(size=3)]


def _jacobian_oracle(xi: np.ndarray) -> np.ndarray:
    """int_0^1 exp(s ad_xi) ds from the block exponential [[ad, I], [0, 0]]."""
    block = np.zeros((12, 12))
    block[:6, :6] = ad_se3(xi)
    block[:6, 6:] = np.eye(6)
    return np.asarray(expm(block)[:6, 6:])


ANGLES = (0.0, 1e-9, 1e-4, 0.5 * Q_SERIES_ANGLE, 2.0 * Q_SERIES_ANGLE, 0.7, 2.0, 3.0)


@pytest.mark.parametrize("angle", ANGLES)
def test_exp_log_round_trip(angle: float) -> None:
    rng = np.random.default_rng(5186)
    for _ in range(8):
        xi = _twist(rng, angle)
        transform = exp_se3(xi)
        assert np.max(np.abs(log_se3(transform) - xi)) <= ROUND_TRIP_TOL
        assert np.max(np.abs(exp_se3(log_se3(transform)) - transform)) <= ROUND_TRIP_TOL
        assert np.array_equal(vee_se3(hat_se3(xi)), xi)


@pytest.mark.parametrize("angle", ANGLES)
def test_left_jacobian_matches_expm_oracle(angle: float) -> None:
    rng = np.random.default_rng(51862)
    for _ in range(8):
        xi = _twist(rng, angle)
        assert np.max(np.abs(left_jacobian_se3(xi) - _jacobian_oracle(xi))) <= ORACLE_TOL
        assert np.max(np.abs(right_jacobian_se3(xi) - _jacobian_oracle(-xi))) <= ORACLE_TOL


@pytest.mark.parametrize("angle", ANGLES)
def test_jacobian_inverses_and_adjoint_identity(angle: float) -> None:
    rng = np.random.default_rng(51863)
    xi = _twist(rng, angle)
    left, right = left_jacobian_se3(xi), right_jacobian_se3(xi)
    np.testing.assert_allclose(left_jacobian_se3_inverse(xi) @ left, np.eye(6), atol=1e-12)
    np.testing.assert_allclose(right_jacobian_se3_inverse(xi) @ right, np.eye(6), atol=1e-12)
    np.testing.assert_allclose(left, adjoint_se3(exp_se3(xi)) @ right, atol=1e-12)


def test_q_block_taylor_crossover_is_continuous() -> None:
    rng = np.random.default_rng(51864)
    xi = _twist(rng, Q_SERIES_ANGLE)
    below = barfoot_q(xi[:3] * (1.0 - 1e-9), xi[3:])
    above = barfoot_q(xi[:3] * (1.0 + 1e-9), xi[3:])
    np.testing.assert_allclose(below, above, atol=1e-12)


def test_adjoint_time_derivative_matches_finite_difference() -> None:
    rng = np.random.default_rng(51865)
    g0, xi = exp_se3(_twist(rng, 0.8)), _twist(rng, 1.3)
    step = 1e-5
    plus = adjoint_se3(g0 @ exp_se3(step * xi))
    minus = adjoint_se3(g0 @ exp_se3(-step * xi))
    numeric = (plus - minus) / (2.0 * step)
    np.testing.assert_allclose(se3_adjoint_time_derivative(g0, xi), numeric, atol=1e-8)


def test_variational_matrix_transform_rule() -> None:
    """Body A maps to spatial (Ad_dot + Ad A) Ad^-1; A_b = -ad_xi maps to zero."""
    rng = np.random.default_rng(51866)
    g, xi = exp_se3(_twist(rng, 1.1)), _twist(rng, 0.9)
    assert np.max(np.abs(transform_se3_variational_matrix(-ad_se3(xi), g, xi))) <= 1e-12
    a_body = rng.normal(size=(6, 6))
    ad_g = adjoint_se3(g)
    expected = (se3_adjoint_time_derivative(g, xi) + ad_g @ a_body) @ np.linalg.inv(ad_g)
    np.testing.assert_allclose(
        transform_se3_variational_matrix(a_body, g, xi), expected, atol=1e-12
    )


def test_validate_se3_rejects_non_rigid_transforms() -> None:
    good = exp_se3(np.r_[0.3, -0.2, 0.1, 1.0, 2.0, 3.0])
    assert np.array_equal(validate_se3(good), good)
    sheared = good.copy()
    sheared[0, 1] += 1e-3
    reflected = good @ np.diag([-1.0, 1.0, 1.0, 1.0])
    bad_row = good.copy()
    bad_row[3, 0] = 0.5
    for matrix in (sheared, reflected, bad_row, np.eye(3)):
        with pytest.raises(ValueError):
            validate_se3(matrix)


@pytest.mark.parametrize("bad", [np.full(6, np.nan), np.r_[np.inf, np.zeros(5)], np.zeros(5)])
def test_twist_inputs_fail_closed(bad: np.ndarray) -> None:
    for function in (hat_se3, exp_se3, ad_se3, left_jacobian_se3, right_jacobian_se3_inverse):
        with pytest.raises(ValueError):
            function(bad)


def test_matrix_inputs_fail_closed() -> None:
    g, xi = np.eye(4), np.zeros(6)
    nan_transform = g.copy()
    nan_transform[0, 3] = np.nan
    for call in (
        lambda: log_se3(nan_transform),
        lambda: adjoint_se3(np.eye(3)),
        lambda: transform_se3_variational_matrix(np.zeros((5, 5)), g, xi),
        lambda: transform_se3_variational_matrix(np.full((6, 6), np.inf), g, xi),
    ):
        with pytest.raises(ValueError):
            call()
