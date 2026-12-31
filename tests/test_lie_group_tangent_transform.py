"""Lie-group tangent chart transforms (#5186)."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pytest
from scipy.linalg import expm

from src.tools.rotation_reference_examples import (
    euler_zyx_to_rotation,
    quaternion_to_rotation,
    rotation_to_euler_zyx,
    rotation_to_quaternion,
)
from src.tools.so3_tangent_transform import (
    ADJOINT_FD_DT,
    ADJOINT_FD_EPS,
    body_to_spatial_omega,
    chart_pushforward_matrix,
    omega_evolution_jacobian_body,
    omega_evolution_jacobian_spatial,
    propagate_rotation_body,
    so3_expm,
    so3_hat,
    so3_log,
    state_transition_chart_change,
)

Chart = Callable[[np.ndarray], np.ndarray]
RotFrom = Callable[[np.ndarray], np.ndarray]


def _random_rotation(rng: np.random.Generator) -> np.ndarray:
    axis = rng.normal(size=3)
    axis /= np.linalg.norm(axis)
    angle = float(rng.uniform(0.2, 2.4))
    return propagate_rotation_body(np.eye(3), axis * angle, 1.0)


def _central_jacobian(func: Chart, centre: np.ndarray, eps: float) -> np.ndarray:
    """Central-difference Jacobian of an R3 -> R3 map."""
    jac = np.zeros((3, 3))
    for axis in range(3):
        delta = np.eye(3)[axis] * eps
        jac[:, axis] = (func(centre + delta) - func(centre - delta)) / (2.0 * eps)
    return jac


def test_chart_pushforward_matrix_identity() -> None:
    """Synthetic matrices satisfy A_y = (Tdot + T A_x) T^{-1}."""
    rng = np.random.default_rng(5188)
    linearisation_x = rng.normal(size=(3, 3))
    transform = rng.normal(size=(3, 3)) + np.eye(3) * 2.0
    transform_dot = rng.normal(size=(3, 3)) * 0.05
    expected = (transform_dot + transform @ linearisation_x) @ np.linalg.inv(transform)
    pushed = chart_pushforward_matrix(linearisation_x, transform, transform_dot)
    np.testing.assert_allclose(pushed, expected, rtol=0.0, atol=1e-12)


def test_spatial_body_rate_jacobian_is_adjoint_equivariant() -> None:
    """Rate-map Jacobians satisfy A_s = (R A_b) R^{-1} (T = R, Tdot = 0).

    This is the adjoint property of the one-step rate map only; the trajectory
    variational ``A`` with ``Tdot != 0`` is checked against the group flow in
    ``test_left_right_variational_a_from_group_flow_needs_tdot``.
    """
    rng = np.random.default_rng(5186)
    dt = ADJOINT_FD_DT
    eps = ADJOINT_FD_EPS
    for _ in range(48):
        rotation = _random_rotation(rng)
        omega_body = rng.normal(size=3)
        omega_spatial = body_to_spatial_omega(rotation, omega_body)
        a_body = omega_evolution_jacobian_body(rotation, omega_body, dt, eps=eps)
        a_spatial = omega_evolution_jacobian_spatial(rotation, omega_spatial, dt, eps=eps)
        pushed = chart_pushforward_matrix(a_body, rotation, np.zeros((3, 3), dtype=np.float64))
        np.testing.assert_allclose(a_spatial, pushed, rtol=0.0, atol=1e-8)


def test_left_right_variational_a_from_group_flow_needs_tdot() -> None:
    """Body/spatial ``A`` from the real group flow obey ``(Tdot + T A_x) T^{-1}``.

    Constant body rate: ``R(t) = R0 exp(hat(w) t)``.  Perturb the attitude at ``t0``
    by ``exp(eps e_i)`` on the right (body chart) or left (spatial chart) and read
    the perturbation after the flow with ``so3_log``.  Analytically ``A_b = -hat(w)``
    and ``A_s = 0``; here both are measured by finite differences of the group
    operation, with ``T = R(t)`` and ``Tdot`` differenced from the same flow.
    """
    omega = np.array([0.8, -0.5, 0.6])
    rotation_t0 = propagate_rotation_body(np.eye(3), np.array([0.3, 0.9, -0.4]), 1.7)
    assert float(np.linalg.norm(rotation_t0 - np.eye(3))) > 0.5
    eps, half_step = 1.0e-5, 1.0e-3

    def reference(tau: float) -> np.ndarray:
        return np.asarray(rotation_t0 @ so3_expm(omega, tau), dtype=float)

    def variational(tau: float, chart: str) -> np.ndarray:
        """d xi(tau) / d xi(0) by central differences, ``xi`` in the given chart."""
        jac = np.zeros((3, 3))
        ref = reference(tau)
        for axis in range(3):
            outs = []
            for sign in (1.0, -1.0):
                pert = so3_expm(np.eye(3)[axis], sign * eps)
                if chart == "body":
                    flowed = rotation_t0 @ pert @ so3_expm(omega, tau)
                    outs.append(so3_log(ref.T @ flowed))
                else:
                    flowed = pert @ rotation_t0 @ so3_expm(omega, tau)
                    outs.append(so3_log(flowed @ ref.T))
            jac[:, axis] = (outs[0] - outs[1]) / (2.0 * eps)
        return jac

    def a_from_flow(chart: str) -> np.ndarray:
        plus, minus = variational(half_step, chart), variational(-half_step, chart)
        return np.asarray((plus - minus) / (2.0 * half_step))

    a_body, a_spatial = a_from_flow("body"), a_from_flow("spatial")
    t_dot = (reference(half_step) - reference(-half_step)) / (2.0 * half_step)
    np.testing.assert_allclose(a_body, -so3_hat(omega), atol=1e-5)
    np.testing.assert_allclose(a_spatial, np.zeros((3, 3)), atol=1e-5)
    pushed = chart_pushforward_matrix(a_body, rotation_t0, t_dot)
    np.testing.assert_allclose(pushed, a_spatial, atol=1e-5)
    # Non-vacuity: dropping Tdot, flipping its sign, or using T^T all miss badly.
    for wrong in (
        chart_pushforward_matrix(a_body, rotation_t0, np.zeros((3, 3))),
        chart_pushforward_matrix(a_body, rotation_t0, -t_dot),
        chart_pushforward_matrix(a_body, rotation_t0.T, t_dot.T),
    ):
        assert float(np.linalg.norm(wrong - a_spatial)) > 0.3


def test_quaternion_to_euler_chart_change_matches_rule() -> None:
    """``A_euler = (Tdot + T A_quat) T^{-1}`` with every term measured from the flow.

    ``A_quat``/``A_euler`` are time-derivatives of the variational flow matrices of
    ``R(t) = R0 exp(hat(w) t)`` in each chart (vector-part quaternion, ZYX Euler),
    and ``T(t) = D(euler o quat^{-1})`` is differenced in the same way.  The attitude
    is far from identity and the pitch is away from gimbal lock.
    """
    omega = np.array([0.8, -0.5, 0.6])
    rotation_t0 = euler_zyx_to_rotation(0.7, 0.4, -0.5)
    eps, half_step = 1.0e-5, 1.0e-3

    def quat_chart(rot: np.ndarray) -> np.ndarray:
        return np.asarray(rotation_to_quaternion(rot)[1:], dtype=float)

    def rot_from_quat(vec: np.ndarray) -> np.ndarray:
        return np.asarray(
            quaternion_to_rotation(np.array([np.sqrt(1.0 - vec @ vec), *vec])), dtype=float
        )

    def euler_chart(rot: np.ndarray) -> np.ndarray:
        return np.asarray(rotation_to_euler_zyx(rot), dtype=float)

    def rot_from_euler(angles: np.ndarray) -> np.ndarray:
        return np.asarray(
            euler_zyx_to_rotation(float(angles[0]), float(angles[1]), float(angles[2])),
            dtype=float,
        )

    def rate(chart: Chart, rot_from: RotFrom) -> np.ndarray:
        centre = chart(rotation_t0)

        def phi(tau: float) -> np.ndarray:
            return _central_jacobian(
                lambda x: chart(rot_from(x) @ so3_expm(omega, tau)), centre, eps
            )

        return np.asarray((phi(half_step) - phi(-half_step)) / (2.0 * half_step))

    def transform(tau: float) -> np.ndarray:
        """T(tau) = d euler / d quat at the reference attitude R(t0 + tau)."""
        centre = quat_chart(rotation_t0 @ so3_expm(omega, tau))
        return _central_jacobian(lambda x: euler_chart(rot_from_quat(x)), centre, eps)

    a_quat = rate(quat_chart, rot_from_quat)
    a_euler = rate(euler_chart, rot_from_euler)
    t_mat = transform(0.0)
    t_dot = (transform(half_step) - transform(-half_step)) / (2.0 * half_step)
    pushed = chart_pushforward_matrix(a_quat, t_mat, t_dot)
    np.testing.assert_allclose(pushed, a_euler, atol=2e-5)
    # Non-vacuity: Tdot, the linearisation, and the transform sign all matter.
    assert float(np.linalg.norm(t_dot @ np.linalg.inv(t_mat))) > 0.1
    for wrong in (
        chart_pushforward_matrix(a_quat, t_mat, np.zeros((3, 3))),
        chart_pushforward_matrix(np.eye(3), t_mat, t_dot),
        chart_pushforward_matrix(a_quat, t_mat, -t_dot),
        chart_pushforward_matrix(a_quat, -t_mat, t_dot),
    ):
        assert float(np.linalg.norm(wrong - a_euler)) > 0.1


def test_round_trip_log_exp_across_angle_regimes() -> None:
    rng = np.random.default_rng(5190)
    angles = [1e-9, 1e-7, 1e-4, 0.3, 1.2, np.pi / 2 - 1e-9, np.pi / 2 + 1e-9]
    angles += [2.5, np.pi - 1e-3, np.pi - 1e-6, np.pi - 1e-9]
    for angle in angles:
        for _ in range(8):
            axis = rng.normal(size=3)
            axis /= np.linalg.norm(axis)
            omega = axis * angle
            recovered = so3_log(so3_expm(omega, 1.0))
            np.testing.assert_allclose(recovered, omega, rtol=0.0, atol=1e-8)


def test_exp_log_exp_is_identity_at_and_near_pi() -> None:
    rng = np.random.default_rng(5191)
    axes = [np.eye(3)[k] for k in range(3)] + [-np.eye(3)[0], np.ones(3) / np.sqrt(3.0)]
    axes += [v / np.linalg.norm(v) for v in rng.normal(size=(5, 3))]
    for axis in axes:
        for angle in (np.pi, np.pi - 1e-12):
            rotation = so3_expm(axis * angle, 1.0)
            omega = so3_log(rotation)
            np.testing.assert_allclose(float(np.linalg.norm(omega)), angle, rtol=0.0, atol=1e-7)
            np.testing.assert_allclose(so3_expm(omega, 1.0), rotation, atol=1e-9)


def test_log_is_principal_branch() -> None:
    omega = np.array([0.0, 0.0, 1.0]) * (np.pi + 0.5)
    recovered = so3_log(so3_expm(omega, 1.0))
    np.testing.assert_allclose(recovered, np.array([0.0, 0.0, -(np.pi - 0.5)]), atol=1e-12)


_PI_AXES: list[np.ndarray] = (
    [np.eye(3)[k] for k in range(3)]
    + [-np.eye(3)[k] for k in range(3)]
    + [
        np.array(seed, dtype=np.float64) / np.linalg.norm(seed)
        for seed in (
            [1.0, 1.0, 1.0],
            [1.0, -2.0, 0.5],
            [-3.0, 1.0, 4.0],
            [-0.1, -0.7, 0.7],
        )
    ]
)


@pytest.mark.parametrize("axis", _PI_AXES)
def test_log_axis_sign_at_pi_is_canonical(axis: np.ndarray) -> None:
    """The documented postcondition: at pi the largest-magnitude component is >= 0."""
    omega = so3_log(so3_expm(axis * np.pi, 1.0))
    np.testing.assert_allclose(float(np.linalg.norm(omega)), np.pi, rtol=0.0, atol=1e-9)
    assert omega[int(np.argmax(np.abs(omega)))] > 0.0


def test_log_of_negative_e1_pi_rotation() -> None:
    """``exp(hat(-e1) pi)`` is the canonical case and must log to ``(+pi, 0, 0)``."""
    rotation = so3_expm(-np.eye(3)[0] * np.pi, 1.0)
    np.testing.assert_allclose(so3_log(rotation), [np.pi, 0.0, 0.0], rtol=0.0, atol=1e-9)


@pytest.mark.parametrize("axis", _PI_AXES)
def test_log_at_pi_does_not_depend_on_the_supplied_axis_sign(axis: np.ndarray) -> None:
    """``n`` and ``-n`` generate the same pi rotation, so one log must come back.

    The sign of a pi axis is not recoverable from the matrix, so it must be decided
    by the rule alone and never by the rounding residue of how ``R`` was built.
    """
    from_plus = so3_log(so3_expm(axis * np.pi, 1.0))
    from_minus = so3_log(so3_expm(-axis * np.pi, 1.0))
    np.testing.assert_allclose(from_plus, from_minus, rtol=0.0, atol=1e-12)


@pytest.mark.parametrize("axis", _PI_AXES[:6])
def test_log_below_pi_residue_floor_is_still_a_valid_log(axis: np.ndarray) -> None:
    """Canonicalising the pi sign must not break ``exp(log(R)) == R`` just below pi."""
    angle = np.pi - 1.0e-12
    rotation = so3_expm(axis * angle, 1.0)
    omega = so3_log(rotation)
    np.testing.assert_allclose(float(np.linalg.norm(omega)), angle, rtol=0.0, atol=1e-9)
    np.testing.assert_allclose(so3_expm(omega, 1.0), rotation, atol=1e-9)


def test_log_below_pi_keeps_a_signed_axis_the_canonical_rule_would_flip() -> None:
    """Non-vacuity: 1e-9 of ``sin(theta)`` is signal, so the true axis survives.

    Without this, always applying the largest-component rule would satisfy every
    other test here while destroying the principal branch below pi.
    """
    axis = np.array([0.436, -0.873, 0.218], dtype=np.float64)
    omega = axis / np.linalg.norm(axis) * (np.pi - 1.0e-9)
    recovered = so3_log(so3_expm(omega, 1.0))
    np.testing.assert_allclose(recovered, omega, rtol=0.0, atol=1e-8)
    assert recovered[int(np.argmax(np.abs(recovered)))] < 0.0


@pytest.mark.parametrize(
    "matrix",
    [
        np.eye(2),
        np.zeros(9),
        so3_expm(np.array([0.2, 0.1, -0.3]), 1.0) * 1.001,
        np.diag([1.0, 1.0, -1.0]),  # orthogonal, det -1
        np.where(np.eye(3) > 0, np.nan, 0.0),
    ],
)
def test_log_rejects_invalid_rotations(matrix: np.ndarray) -> None:
    with pytest.raises(ValueError):
        so3_log(matrix)


# ---------------------------------------------------------------------------
# Phi(t): the finite-interval propagator between charts (slice 5, #5186).
#
# ``A(t)`` transforms with a rate term at one instant; ``Phi(t,s)`` transforms with a
# chart map at *each* end: ``Phi_y(t,s) = T(t) Phi_x(t,s) T(s)^{-1}``.  These tests pin
# that rule against an independent flow integration of the pushed linearisation, so the
# pair of rules is checked as one statement rather than two guesses.
# ---------------------------------------------------------------------------

_TRAJECTORY_OMEGA = np.array([0.8, -0.5, 0.6], dtype=np.float64)
_TRAJECTORY_ROT0 = np.asarray(euler_zyx_to_rotation(0.7, 0.4, -0.5), dtype=np.float64)
# A generic, stable, non-skew linearisation: skew-only data would let a similarity
# masquerade as the correct rule, and an unstable one would swamp the tolerance budget.
CONSTANT_A_X = np.array(
    [[-0.4, 0.9, 0.2], [0.1, -0.7, 0.5], [-0.3, 0.2, -0.5]],
    dtype=np.float64,
)
_PHI_START = 0.35
_PHI_STOP = 1.15


def _attitude_chart() -> tuple[Callable[[float], np.ndarray], Callable[[float], np.ndarray]]:
    """Return the moving attitude chart ``T(tau)`` and its exact rate ``hat(omega) T``."""

    def chart(tau: float) -> np.ndarray:
        return np.asarray(so3_expm(_TRAJECTORY_OMEGA, tau) @ _TRAJECTORY_ROT0, dtype=float)

    def rate(tau: float) -> np.ndarray:
        return np.asarray(so3_hat(_TRAJECTORY_OMEGA) @ chart(tau), dtype=float)

    return chart, rate


def _rk4_flow(
    a_of_t: Callable[[float], np.ndarray],
    start: float,
    stop: float,
    steps: int,
) -> np.ndarray:
    """Integrate ``dPhi/dt = A(t) Phi`` with ``Phi(start) = I`` by classic RK4."""
    phi = np.eye(3)
    h = (stop - start) / steps
    for k in range(steps):
        t = start + k * h
        k1 = a_of_t(t) @ phi
        k2 = a_of_t(t + 0.5 * h) @ (phi + 0.5 * h * k1)
        k3 = a_of_t(t + 0.5 * h) @ (phi + 0.5 * h * k2)
        k4 = a_of_t(t + h) @ (phi + h * k3)
        phi = phi + (h / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
    return phi


def _pushed_linearisation(chart: Chart, rate: Chart) -> Callable[[float], np.ndarray]:
    """``A_y(tau) = (Tdot + T A_x) T^{-1}`` for the constant body-chart ``A_x``."""
    return lambda tau: chart_pushforward_matrix(CONSTANT_A_X, chart(tau), rate(tau))


def test_pushed_propagator_matches_the_flow_of_the_pushed_linearisation() -> None:
    """The endpoint rule is the exact flow of the pushed equation, tolerance measured.

    ``A_x`` is constant, so ``Phi_x(t,s) = expm(A_x (t-s))`` is analytic and the reference
    is an independent RK4 integration of ``dPhi/dt = A_y(t) Phi``.  The refinement ratio
    is asserted so the tolerance rests on measured discretisation order, not on a
    constant loosened until the test went green.
    """
    chart, rate = _attitude_chart()
    a_y = _pushed_linearisation(chart, rate)
    rule = state_transition_chart_change(
        np.asarray(expm(CONSTANT_A_X * (_PHI_STOP - _PHI_START))),
        chart(_PHI_STOP),
        chart(_PHI_START),
    )
    coarse = _rk4_flow(a_y, _PHI_START, _PHI_STOP, 60)
    fine = _rk4_flow(a_y, _PHI_START, _PHI_STOP, 120)
    coarse_err = float(np.max(np.abs(coarse - rule)))
    fine_err = float(np.max(np.abs(fine - rule)))
    assert fine_err < 0.2 * coarse_err, (coarse_err, fine_err)
    np.testing.assert_allclose(rule, fine, rtol=0.0, atol=1e-10)


def test_pushed_propagator_starts_at_identity_and_stays_invertible() -> None:
    """Post: ``Phi_y(s,s) = I`` exactly, and the rule never loses rank on the trajectory."""
    chart, _ = _attitude_chart()
    np.testing.assert_allclose(
        state_transition_chart_change(np.eye(3), chart(0.7), chart(0.7)),
        np.eye(3),
        rtol=0.0,
        atol=1e-15,
    )
    for tau in (0.0, 0.4, _PHI_STOP):
        propagated = state_transition_chart_change(
            np.asarray(expm(CONSTANT_A_X * (tau - _PHI_START))),
            chart(tau),
            chart(_PHI_START),
        )
        assert abs(float(np.linalg.det(propagated))) > 0.1


def test_propagator_chart_change_needs_a_chart_at_each_end() -> None:
    """Non-vacuity: the same-time similarity and the untransformed map are both wrong.

    Feeding one endpoint twice, or the identity, still returns an invertible matrix that
    looks like a propagator; only the flow comparison below separates it from the rule.
    """
    chart, rate = _attitude_chart()
    a_y = _pushed_linearisation(chart, rate)
    phi_x = np.asarray(expm(CONSTANT_A_X * (_PHI_STOP - _PHI_START)))
    rule = state_transition_chart_change(phi_x, chart(_PHI_STOP), chart(_PHI_START))
    flow = _rk4_flow(a_y, _PHI_START, _PHI_STOP, 400)
    wrong_single_chart = state_transition_chart_change(phi_x, chart(_PHI_STOP), chart(_PHI_STOP))
    wrong_plain_similarity = state_transition_chart_change(phi_x, chart(_PHI_STOP), np.eye(3))
    for wrong in (wrong_single_chart, wrong_plain_similarity):
        assert float(np.max(np.abs(wrong - rule))) > 0.05
        assert float(np.max(np.abs(wrong - flow))) > 0.05
    assert float(np.max(np.abs(flow - rule))) < 1e-10


def test_propagator_chart_change_composes_over_an_intermediate_time() -> None:
    """``Phi(t,r) = Phi(t,s) Phi(s,r)`` survives the chart change; the diagonal rate does not.

    Purely algebraic, so the tolerance is the round-off floor: it is the composition law
    that forces ``T(s)^{-1}`` onto the right-hand end of the rule.
    """
    chart, _ = _attitude_chart()
    mid = 0.5 * (_PHI_START + _PHI_STOP)

    def phi_x(span_start: float, span_stop: float) -> np.ndarray:
        return np.asarray(expm(CONSTANT_A_X * (span_stop - span_start)))

    whole = state_transition_chart_change(
        phi_x(_PHI_START, _PHI_STOP), chart(_PHI_STOP), chart(_PHI_START)
    )
    halves = state_transition_chart_change(
        phi_x(mid, _PHI_STOP), chart(_PHI_STOP), chart(mid)
    ) @ state_transition_chart_change(phi_x(_PHI_START, mid), chart(mid), chart(_PHI_START))
    np.testing.assert_allclose(whole, halves, rtol=0.0, atol=1e-13)


def test_diagonal_rate_of_pushed_propagator_is_the_pushed_linearisation() -> None:
    """The two rules are one statement: ``d/dt Phi_y(t,s)`` at ``t=s`` is ``A_y(s)``.

    Not ``T_dot + T A_x`` — the right-hand ``T(s)^{-1}`` is what turns the propagator's
    diagonal rate into the linearisation, and the refinement below shows the residual is
    truncation error, so the tolerance is measured rather than assumed.
    """
    chart, rate = _attitude_chart()
    centre = 0.9
    chart_s = chart(centre)

    def diagonal_rate(step: float) -> np.ndarray:
        plus = state_transition_chart_change(
            np.asarray(expm(CONSTANT_A_X * step)), chart(centre + step), chart_s
        )
        minus = state_transition_chart_change(
            np.asarray(expm(CONSTANT_A_X * -step)), chart(centre - step), chart_s
        )
        return (plus - minus) / (2.0 * step)

    a_y = chart_pushforward_matrix(CONSTANT_A_X, chart_s, rate(centre))
    coarse, fine = diagonal_rate(2.0e-3), diagonal_rate(1.0e-3)
    np.testing.assert_allclose(fine, a_y, rtol=0.0, atol=1e-6)
    assert float(np.max(np.abs(fine - a_y))) < 0.4 * float(np.max(np.abs(coarse - a_y)))
    assert float(np.max(np.abs(a_y - (rate(centre) + chart_s @ CONSTANT_A_X)))) > 0.1


def test_quaternion_to_euler_propagator_chart_change_matches_rule() -> None:
    """The endpoint rule holds across the quaternion -> ZYX Euler chart on a moving attitude.

    ``T`` and ``T_dot`` are differenced from the same chart maps, so both sides of the
    comparison share one finite-difference floor; that floor is measured below instead of
    being absorbed by a tolerance loosened until the comparison passed.
    """
    attitude, _ = _attitude_chart()
    start, stop = 0.6, 1.0
    eps = 1.0e-5

    def rot_from_quat(vec: np.ndarray) -> np.ndarray:
        return np.asarray(
            quaternion_to_rotation(np.array([np.sqrt(1.0 - vec @ vec), *vec])), dtype=float
        )

    def to_euler(vec: np.ndarray) -> np.ndarray:
        return np.asarray(rotation_to_euler_zyx(rot_from_quat(vec)), dtype=float)

    def pushforward(tau: float, step: float = eps) -> np.ndarray:
        """``T(tau) = d euler / d quat`` at the reference attitude ``R(tau)``."""
        centre = np.asarray(rotation_to_quaternion(attitude(tau))[1:], dtype=float)
        return _central_jacobian(to_euler, centre, step)

    assert float(np.max(np.abs(pushforward(start) - pushforward(start, 0.1 * eps)))) < 1e-7

    cached: dict[float, np.ndarray] = {}

    def a_euler(tau: float) -> np.ndarray:
        """Pushed linearisation from the same differenced ``T``, cached on the RK4 grid."""
        if tau not in cached:
            half = 5.0e-4
            rate = (pushforward(tau + half) - pushforward(tau - half)) / (2.0 * half)
            cached[tau] = chart_pushforward_matrix(CONSTANT_A_X, pushforward(tau), rate)
        return cached[tau]

    rule = state_transition_chart_change(
        np.asarray(expm(CONSTANT_A_X * (stop - start))), pushforward(stop), pushforward(start)
    )
    flow = _rk4_flow(a_euler, start, stop, 60)
    np.testing.assert_allclose(rule, flow, rtol=0.0, atol=1e-6)
    assert float(np.linalg.norm(rule - np.eye(3))) > 0.1


@pytest.mark.parametrize(
    "matrix",
    [
        np.eye(2),
        np.zeros(9),
        np.where(np.eye(3) > 0, np.nan, 0.0),
        np.where(np.eye(3) > 0, np.inf, 0.0),
        3.0,
    ],
)
def test_propagator_chart_change_rejects_invalid_matrices(matrix: np.ndarray) -> None:
    """Pre: every operand is a finite square matrix of the same shape."""
    chart, _ = _attitude_chart()
    valid = chart(_PHI_STOP)
    with pytest.raises(ValueError):
        state_transition_chart_change(matrix, valid, valid)
    with pytest.raises(ValueError):
        state_transition_chart_change(np.eye(3), matrix, valid)
    with pytest.raises(ValueError):
        state_transition_chart_change(np.eye(3), valid, matrix)


def test_propagator_chart_change_rejects_a_singular_chart() -> None:
    """A gimbal-lock Euler pushforward is singular, so the rule must fail closed."""
    locked = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, 0.0, 1.0]])
    assert float(np.linalg.det(locked)) == 0.0
    with pytest.raises(ValueError):
        state_transition_chart_change(np.eye(3), locked, np.eye(3))
    with pytest.raises(ValueError):
        state_transition_chart_change(np.eye(3), np.eye(3), locked)
