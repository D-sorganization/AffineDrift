"""Planar modal pendulum with inextensible foreshortening (Part 4 benchmark)."""

from __future__ import annotations

import numpy as np
from numpy.polynomial.legendre import leggauss

LENGTH = 1.1
DENSITY = 0.1
HEAD_MASS = 0.2
PIVOT_INERTIA = 0.4
GRAVITY_M_S2 = 9.81
STIFFNESS = 2500.0
DAMPING = 0.8

A = DENSITY * LENGTH / 5 + HEAD_MASS
B = DENSITY * LENGTH**2 / 4 + HEAD_MASS * LENGTH
J0 = PIVOT_INERTIA + DENSITY * LENGTH**3 / 3 + HEAD_MASS * LENGTH**2
P = DENSITY * LENGTH**2 / 2 + HEAD_MASS * LENGTH
Q = DENSITY * LENGTH / 3 + HEAD_MASS

# φ=(s/L)². ∂b/∂η · (J b) integrates to μ/9 on the shaft and 2 m_H/(3L) at the head.
_SHAFT_CROSS_DENSITY = 1.0 / 9.0
_HEAD_CROSS_DENSITY = 2.0 / 3.0
# ∫_0^L f² ds = 16/(63 L) and f(L)² = 16/(9 L²).
_MODAL_INTEGRAL_NUMERATOR = 16.0
_SHAFT_MODAL_DENOMINATOR = 63.0
_HEAD_MODAL_DENOMINATOR = 9.0
GEOMETRIC_STIFFENING_RATIO = 1.0 / 3.0


def _require_shaft_geometry(length: float, density: float, head_mass: float) -> None:
    """Reject a non-physical shaft length or mass."""
    if length <= 0.0:
        raise ValueError(f"length must be positive, got {length}")
    if density < 0.0:
        raise ValueError(f"density must be non-negative, got {density}")
    if head_mass < 0.0:
        raise ValueError(f"head_mass must be non-negative, got {head_mass}")


def foreshortening_inertia_coefficients(
    length: float, density: float, head_mass: float
) -> tuple[float, float]:
    """Return ``(β_B, β_A)`` for the assumed shape φ=(s/L)².

    β_B multiplies η² in the cross inertia and has units of linear density
    (mass per length). β_A multiplies η² in the modal inertia and has units of
    mass per length squared. Both are exact for ``u_ax(s) = ½ η² ∫ φ'²``.

    Preconditions:
        ``length`` > 0 and ``density``, ``head_mass`` >= 0.
    """
    _require_shaft_geometry(length, density, head_mass)
    cross = _SHAFT_CROSS_DENSITY * density + _HEAD_CROSS_DENSITY * head_mass / length
    modal = _MODAL_INTEGRAL_NUMERATOR * (
        density / (_SHAFT_MODAL_DENOMINATOR * length)
        + head_mass / (_HEAD_MODAL_DENOMINATOR * length**2)
    )
    return cross, modal


CROSS_MASS_ETA2, MODAL_MASS_ETA2 = foreshortening_inertia_coefficients(LENGTH, DENSITY, HEAD_MASS)


def omitted_quartic_pivot_coefficient() -> float:
    """Return C for the pivot inertia ``C η⁴`` left out of ``mass``.

    Axial foreshortening is proportional to η², and its square adds this
    rotational inertia. The published model stops at η², so ``velocity_bias``
    does not include the Christoffel load of this term.
    """
    return 4.0 * (
        DENSITY / (_SHAFT_MODAL_DENOMINATOR * LENGTH)
        + HEAD_MASS / (_HEAD_MODAL_DENOMINATOR * LENGTH**2)
    )


def phi(arc: float) -> float:
    """Return the trial shape value φ(s)."""
    return (arc / LENGTH) ** 2


def foreshorten_density(arc: float) -> float:
    """Return the φ'² weight in ``u_ax(s) = ½ ∫₀ˢ φ'(ξ)² dξ η²``."""
    return 4.0 * arc**3 / (3.0 * LENGTH**4)


def body_point(arc: float, eta: float) -> np.ndarray:
    """Return the body-frame placement with quadratic foreshortening."""
    axial = 0.5 * eta**2 * foreshorten_density(arc)
    return np.array([phi(arc) * eta, -(arc - axial)])


def mass(eta: float) -> np.ndarray:
    """Return the Hessian of the foreshortened planar kinetic energy.

    Inertia corrections are kept through η². The placement integral also
    contains a quartic pivot term from squaring axial foreshortening; that
    term is outside this model and is not added to the bias alone.
    """
    inertial = J0 - GEOMETRIC_STIFFENING_RATIO * A * eta**2
    cross = B + CROSS_MASS_ETA2 * eta**2
    modal = A + MODAL_MASS_ETA2 * eta**2
    return np.array([[inertial, cross], [cross, modal]])


def _inertia_eta_derivative(eta: float) -> np.ndarray:
    """Return ∂M/∂η for the published quadratic foreshortening inertia."""
    cross_slope = 2.0 * CROSS_MASS_ETA2 * eta
    modal_slope = 2.0 * MODAL_MASS_ETA2 * eta
    spin_slope = -2.0 * GEOMETRIC_STIFFENING_RATIO * A * eta
    return np.array([[spin_slope, cross_slope], [cross_slope, modal_slope]])


def mass_rate(eta: float, modal_rate: float) -> np.ndarray:
    """Return η̇ times the partial derivative of the inertia matrix."""
    return modal_rate * _inertia_eta_derivative(eta)


def potential(theta: float, eta: float) -> float:
    """Return gravity plus elastic potential with inextensible foreshortening."""
    nodes, weights = quadrature_nodes(12)
    return potential_from_quadrature(eta, theta, nodes, weights)


def gradient(theta: float, eta: float) -> np.ndarray:
    """Return the full potential gradient including O(η) axial gravity."""
    nodes, weights = quadrature_nodes(12)
    return _potential_gradient_quadrature(theta, eta, nodes, weights)


def velocity_bias(theta: float, eta: float, theta_rate: float, modal_rate: float) -> np.ndarray:
    """Return the Christoffel bias of ``mass`` for coordinate rates.

    Inertia depends only on η, so ``theta`` does not enter. The load is
    ``Ṁ v − (0, ½ vᵀ ∂M/∂η v)``, which is the bias of the displayed mass
    matrix and satisfies ``v · h = ½ v · Ṁ v``. Rate products that are not
    derivatives of ``mass`` are omitted; they would source or sink power
    outside the actuator and damper ports.
    """
    _ = theta
    partial = _inertia_eta_derivative(eta)
    spin_slope = float(partial[0, 0])
    cross_slope = float(partial[0, 1])
    modal_slope = float(partial[1, 1])
    metric_power = 0.5 * (
        spin_slope * theta_rate**2
        + 2.0 * cross_slope * theta_rate * modal_rate
        + modal_slope * modal_rate**2
    )
    return np.array(
        [
            modal_rate * (spin_slope * theta_rate + cross_slope * modal_rate),
            modal_rate * (cross_slope * theta_rate + modal_slope * modal_rate) - metric_power,
        ]
    )


def acceleration(state: np.ndarray, torque: float) -> np.ndarray:
    """Solve the coupled force balance with foreshortened inertia and loads."""
    theta, eta, theta_rate, modal_rate = state
    inertial = mass(eta)
    load = velocity_bias(theta, eta, theta_rate, modal_rate) + gradient(theta, eta)
    load[1] += DAMPING * modal_rate
    return np.linalg.solve(inertial, np.array([torque, 0.0]) - load)


def quadrature_nodes(degree: int = 12) -> tuple[np.ndarray, np.ndarray]:
    """Return Gauss–Legendre nodes and weights on [0, L]."""
    nodes, weights = leggauss(degree)
    return (nodes + 1.0) * LENGTH / 2.0, weights * LENGTH / 2.0


def _modal_column(arc: float, eta: float) -> np.ndarray:
    """Return ∂b/∂η for the foreshortened placement at arc length ``arc``."""
    return np.array([phi(arc), eta * foreshorten_density(arc)])


def _rotation(theta: float) -> np.ndarray:
    """Return the planar rotation matrix for angle ``theta``."""
    cos_t, sin_t = np.cos(theta), np.sin(theta)
    return np.array([[cos_t, -sin_t], [sin_t, cos_t]])


def mass_from_quadrature(
    eta: float, theta: float, nodes: np.ndarray, weights: np.ndarray
) -> np.ndarray:
    """Assemble the inertia matrix by integrating the distributed placement."""
    rotation = _rotation(theta)
    assembled = np.diag([PIVOT_INERTIA, 0.0])
    for arc, measure in zip(nodes, weights, strict=True):
        point = body_point(arc, eta)
        theta_column = rotation @ np.array([-point[1], point[0]])
        eta_column = rotation @ _modal_column(arc, eta)
        jacobian = np.column_stack([theta_column, eta_column])
        assembled += DENSITY * measure * jacobian.T @ jacobian
    point = body_point(LENGTH, eta)
    theta_column = rotation @ np.array([-point[1], point[0]])
    eta_column = rotation @ _modal_column(LENGTH, eta)
    jacobian = np.column_stack([theta_column, eta_column])
    assembled += HEAD_MASS * jacobian.T @ jacobian
    return assembled


def potential_from_quadrature(
    eta: float, theta: float, nodes: np.ndarray, weights: np.ndarray
) -> float:
    """Integrate gravitational plus elastic potential from placement."""
    rotation = _rotation(theta)
    energy = 0.5 * STIFFNESS * eta**2
    for arc, measure in zip(nodes, weights, strict=True):
        world = rotation @ body_point(arc, eta)
        energy += DENSITY * measure * GRAVITY_M_S2 * world[1]
    world = rotation @ body_point(LENGTH, eta)
    energy += HEAD_MASS * GRAVITY_M_S2 * world[1]
    return energy


def christoffel_bias_from_quadrature(
    theta: float,
    eta: float,
    theta_rate: float,
    modal_rate: float,
    nodes: np.ndarray,
    weights: np.ndarray,
    eps: float = 1e-8,
) -> np.ndarray:
    """Return the velocity and potential bias by quadrature."""
    load = _potential_gradient_quadrature(theta, eta, nodes, weights)
    rates = np.array([theta_rate, modal_rate])
    for i in range(2):
        for j in range(2):
            for k in range(2):
                christoffel = _christoffel_symbol(i, j, k, theta, eta, nodes, weights, eps)
                load[i] += christoffel * rates[j] * rates[k]
    return load


def _potential_gradient_quadrature(
    theta: float, eta: float, nodes: np.ndarray, weights: np.ndarray, eps: float = 1e-7
) -> np.ndarray:
    """Central-difference gradient of the quadrature potential in ``(theta, eta)``."""
    return np.array(
        [
            (
                potential_from_quadrature(eta, theta + eps, nodes, weights)
                - potential_from_quadrature(eta, theta - eps, nodes, weights)
            )
            / (2.0 * eps),
            (
                potential_from_quadrature(eta + eps, theta, nodes, weights)
                - potential_from_quadrature(eta - eps, theta, nodes, weights)
            )
            / (2.0 * eps),
        ]
    )


def _mass_at(theta: float, eta: float, nodes: np.ndarray, weights: np.ndarray) -> np.ndarray:
    """Return the inertia matrix at the given ``(theta, eta)`` configuration."""
    return mass_from_quadrature(eta, theta, nodes, weights)


def _christoffel_symbol(
    i: int,
    j: int,
    k: int,
    theta: float,
    eta: float,
    nodes: np.ndarray,
    weights: np.ndarray,
    eps: float,
) -> float:
    """Christoffel symbol Γ^k_ij for configuration metric derivatives."""

    def shift(angle_delta: float, modal_delta: float) -> np.ndarray:
        """Evaluate inertia after a finite shift in ``theta`` and ``eta``."""
        return _mass_at(theta + angle_delta, eta + modal_delta, nodes, weights)

    dM_ij_dk = (
        shift(eps if k == 0 else 0.0, eps if k == 1 else 0.0)[i, j]
        - shift(-(eps if k == 0 else 0.0), -(eps if k == 1 else 0.0))[i, j]
    ) / (2.0 * eps)
    dM_ik_dj = (
        shift(eps if j == 0 else 0.0, eps if j == 1 else 0.0)[i, k]
        - shift(-(eps if j == 0 else 0.0), -(eps if j == 1 else 0.0))[i, k]
    ) / (2.0 * eps)
    dM_jk_di = (
        shift(eps if i == 0 else 0.0, eps if i == 1 else 0.0)[j, k]
        - shift(-(eps if i == 0 else 0.0), -(eps if i == 1 else 0.0))[j, k]
    ) / (2.0 * eps)
    return float(0.5 * (dM_ij_dk + dM_ik_dj - dM_jk_di))


def arc_length_residual(eta: float, segments: int = 128) -> float:
    """Return |measured centerline length − L| with foreshortening."""
    if eta == 0.0:
        return 0.0
    arcs = np.linspace(0.0, LENGTH, segments)
    points = np.array([body_point(arc, eta) for arc in arcs])
    deltas = np.diff(points, axis=0)
    measured = float(np.sum(np.linalg.norm(deltas, axis=1)))
    return abs(measured - LENGTH)


def arc_length_without_foreshortening(eta: float, segments: int = 128) -> float:
    """Return |measured length − L| when axial foreshortening is omitted."""
    if eta == 0.0:
        return 0.0
    arcs = np.linspace(0.0, LENGTH, segments)
    points = np.array([np.array([phi(arc) * eta, -arc]) for arc in arcs])
    deltas = np.diff(points, axis=0)
    measured = float(np.sum(np.linalg.norm(deltas, axis=1)))
    return abs(measured - LENGTH)
