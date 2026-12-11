"""SE(3) adjoint operators for tangent linearisations (#5186)."""

from __future__ import annotations

import numpy as np
import pytest

from src.tools.exponential_coordinates_examples import se3_exp, se3_log
from src.tools.screw_examples import adjoint
from src.tools.se3_tangent_transform import (
    se3_ad_matrix,
    se3_adjoint_and_rate,
    se3_hat,
    se3_vee,
)
from src.tools.so3_tangent_transform import chart_pushforward_matrix

TWIST_SIZE = 6


def _random_twist(rng: np.random.Generator, rotation_scale: float = 1.0) -> np.ndarray:
    twist = rng.normal(size=TWIST_SIZE)
    rotation = twist[:3] / np.linalg.norm(twist[:3]) * rotation_scale
    return np.asarray(np.r_[rotation, twist[3:]], dtype=float)


def _random_se3(rng: np.random.Generator) -> np.ndarray:
    return np.asarray(se3_exp(np.r_[rng.normal(size=3) * 0.5, rng.normal(size=3)]), dtype=float)


def test_hat_vee_round_trip() -> None:
    rng = np.random.default_rng(5186)
    for _ in range(8):
        twist = rng.normal(size=TWIST_SIZE)
        np.testing.assert_allclose(se3_vee(se3_hat(twist)), twist, rtol=0.0, atol=1e-15)


def test_hat_has_the_se3_structure() -> None:
    twist = np.array([0.3, -0.4, 0.5, 1.2, -2.0, 0.7])
    matrix = se3_hat(twist)
    assert matrix.shape == (4, 4)
    np.testing.assert_allclose(matrix[3], np.zeros(4), rtol=0.0, atol=0.0)
    np.testing.assert_allclose(matrix[:3, :3], -matrix[:3, :3].T, rtol=0.0, atol=0.0)
    np.testing.assert_allclose(matrix[:3, 3], twist[3:], rtol=0.0, atol=0.0)


@pytest.mark.parametrize(
    "matrix",
    [
        np.zeros((3, 3)),
        np.eye(4),
        np.full((4, 4), np.nan),
        np.diag([1.0, 0.0, 0.0, 0.0]),
    ],
)
def test_vee_rejects_matrices_outside_se3(matrix: np.ndarray) -> None:
    with pytest.raises(ValueError):
        se3_vee(matrix)


def test_vee_accepts_conjugated_elements_with_rounding() -> None:
    rng = np.random.default_rng(5190)
    transform = _random_se3(rng)
    twist = rng.normal(size=TWIST_SIZE)
    conjugated = transform @ se3_hat(twist) @ np.linalg.inv(transform)
    np.testing.assert_allclose(
        se3_vee(conjugated), adjoint(transform) @ twist, rtol=0.0, atol=1e-10
    )


def test_ad_matrix_matches_the_matrix_commutator() -> None:
    rng = np.random.default_rng(5187)
    for _ in range(8):
        twist, other = rng.normal(size=TWIST_SIZE), rng.normal(size=TWIST_SIZE)
        bracket = se3_hat(twist) @ se3_hat(other) - se3_hat(other) @ se3_hat(twist)
        np.testing.assert_allclose(
            se3_ad_matrix(twist) @ other, se3_vee(bracket), rtol=0.0, atol=1e-14
        )


def test_ad_matrix_is_the_adjoint_derivative_at_the_identity() -> None:
    twist = np.array([0.6, -0.2, 0.4, 1.5, -0.3, 0.8])
    step = 1.0e-6
    measured = (adjoint(se3_exp(step * twist)) - adjoint(se3_exp(-step * twist))) / (2.0 * step)
    np.testing.assert_allclose(measured, se3_ad_matrix(twist), rtol=0.0, atol=1e-8)


def test_adjoint_and_rate_matches_the_flow_derivative() -> None:
    rng = np.random.default_rng(5188)
    base = _random_se3(rng)
    twist = _random_twist(rng, rotation_scale=0.7)
    time, step = 0.3, 1.0e-5

    def flow(tau: float) -> np.ndarray:
        return np.asarray(base @ se3_exp(tau * twist), dtype=float)

    transform, transform_dot = se3_adjoint_and_rate(flow(time), twist)
    measured = (adjoint(flow(time + step)) - adjoint(flow(time - step))) / (2.0 * step)
    np.testing.assert_allclose(transform, adjoint(flow(time)), rtol=0.0, atol=1e-12)
    np.testing.assert_allclose(transform_dot, measured, rtol=0.0, atol=1e-7)


def test_adjoint_and_rate_rejects_invalid_inputs() -> None:
    with pytest.raises(ValueError):
        se3_adjoint_and_rate(np.eye(3), np.zeros(TWIST_SIZE))
    with pytest.raises(ValueError):
        se3_adjoint_and_rate(np.eye(4), np.zeros(5))


def test_left_right_variational_a_for_se3_needs_the_adjoint_rate() -> None:
    """Body/spatial ``A`` are related by ``(Tdot + T A_b) T^{-1}`` with ``T = Ad_g``.

    Constant body twist ``xi``: ``g(t) = g0 exp(hat(xi) t)``.  A perturbation at
    ``t0`` is measured after the flow in the body chart (right) and the spatial
    chart (left); analytically ``A_b = -ad_xi`` and ``A_s = 0``.  Dropping the
    ``Tdot`` term, or flipping its sign, must miss by a wide margin.
    """
    rng = np.random.default_rng(5189)
    base = _random_se3(rng)
    twist = _random_twist(rng, rotation_scale=0.8)
    eps, half_step = 1.0e-6, 1.0e-3

    def reference(tau: float) -> np.ndarray:
        return np.asarray(base @ se3_exp(tau * twist), dtype=float)

    def variational(tau: float, chart: str) -> np.ndarray:
        """d xi(tau) / d xi(0) by central differences in the given chart."""
        jac = np.zeros((TWIST_SIZE, TWIST_SIZE))
        ref = reference(tau)
        ref_inverse = np.linalg.inv(ref)
        for axis in range(TWIST_SIZE):
            outcomes = []
            for sign in (1.0, -1.0):
                perturbation = se3_exp(sign * eps * np.eye(TWIST_SIZE)[axis])
                if chart == "body":
                    flowed = base @ perturbation @ se3_exp(tau * twist)
                    outcomes.append(se3_log(ref_inverse @ flowed))
                else:
                    flowed = perturbation @ base @ se3_exp(tau * twist)
                    outcomes.append(se3_log(flowed @ ref_inverse))
            jac[:, axis] = (outcomes[0] - outcomes[1]) / (2.0 * eps)
        return jac

    def a_from_flow(chart: str) -> np.ndarray:
        plus, minus = variational(half_step, chart), variational(-half_step, chart)
        return np.asarray((plus - minus) / (2.0 * half_step))

    a_body, a_spatial = a_from_flow("body"), a_from_flow("spatial")
    np.testing.assert_allclose(a_body, -se3_ad_matrix(twist), atol=1e-5)
    np.testing.assert_allclose(a_spatial, np.zeros((TWIST_SIZE, TWIST_SIZE)), atol=1e-5)
    transform, transform_dot = se3_adjoint_and_rate(reference(0.0), twist)
    pushed = chart_pushforward_matrix(a_body, transform, transform_dot)
    np.testing.assert_allclose(pushed, a_spatial, atol=1e-5)
    for wrong in (
        chart_pushforward_matrix(a_body, transform, np.zeros((TWIST_SIZE, TWIST_SIZE))),
        chart_pushforward_matrix(a_body, transform, -transform_dot),
    ):
        assert float(np.linalg.norm(wrong - a_spatial)) > 0.3
