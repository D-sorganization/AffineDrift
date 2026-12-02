"""TH-01: cross inertia must follow the foreshortened placement derivative."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pytest

from src.tools.modal_pendulum_foreshortening import (
    DENSITY,
    HEAD_MASS,
    LENGTH,
    PIVOT_INERTIA,
    B,
    body_point,
    foreshortening_inertia_coefficients,
    mass,
    mass_from_quadrature,
    quadrature_nodes,
)

SAMPLE_ETA_M = 0.04
SAMPLE_THETA_RAD = 0.3
PLACEMENT_STEP_M = 1e-7
QUADRATURE_DEGREE = 16


@dataclass(frozen=True)
class _PointLoad:
    """One mass point on the foreshortened centerline."""

    arc_m: float
    eta_m: float
    mass_kg: float


def _rotation(theta: float) -> np.ndarray:
    """Planar rotation used only by the independent inertia oracle."""
    cosine, sine = np.cos(theta), np.sin(theta)
    return np.array([[cosine, -sine], [sine, cosine]])


def _placement_derivative(load: _PointLoad) -> np.ndarray:
    """Central difference of the published body placement."""
    ahead = body_point(load.arc_m, load.eta_m + PLACEMENT_STEP_M)
    behind = body_point(load.arc_m, load.eta_m - PLACEMENT_STEP_M)
    return (ahead - behind) / (2.0 * PLACEMENT_STEP_M)


def _add_point_mass(assembled: np.ndarray, rotation: np.ndarray, load: _PointLoad) -> None:
    """Add one point's kinetic metric using the placement derivative."""
    point = body_point(load.arc_m, load.eta_m)
    theta_column = rotation @ np.array([-point[1], point[0]])
    eta_column = rotation @ _placement_derivative(load)
    jacobian = np.column_stack([theta_column, eta_column])
    assembled += load.mass_kg * jacobian.T @ jacobian


def _inertia_from_placement(eta: float, theta: float) -> np.ndarray:
    """Integrate the kinetic metric of the declared placement."""
    nodes, weights = quadrature_nodes(QUADRATURE_DEGREE)
    rotation = _rotation(theta)
    assembled = np.diag([PIVOT_INERTIA, 0.0])
    for arc, measure in zip(nodes, weights, strict=True):
        load = _PointLoad(arc, eta, DENSITY * float(measure))
        _add_point_mass(assembled, rotation, load)
    _add_point_mass(assembled, rotation, _PointLoad(LENGTH, eta, HEAD_MASS))
    return assembled


def test_quadrature_matches_the_placement_derivative() -> None:
    """The modal column is ∂b/∂η, not the negated foreshortening slope."""
    nodes, weights = quadrature_nodes(QUADRATURE_DEGREE)
    assembled = mass_from_quadrature(SAMPLE_ETA_M, SAMPLE_THETA_RAD, nodes, weights)
    oracle = _inertia_from_placement(SAMPLE_ETA_M, SAMPLE_THETA_RAD)
    np.testing.assert_allclose(assembled, oracle, atol=1e-8)


def test_closed_form_cross_inertia_adds_the_positive_correction() -> None:
    """Direct integration gives B(η) = B + β_B η² with β_B = μ/9 + 2 m_H/(3L)."""
    beta = DENSITY / 9.0 + 2.0 * HEAD_MASS / (3.0 * LENGTH)
    cross, _modal = foreshortening_inertia_coefficients(LENGTH, DENSITY, HEAD_MASS)
    assert cross == pytest.approx(beta)
    assert mass(SAMPLE_ETA_M)[0, 1] == pytest.approx(B + beta * SAMPLE_ETA_M**2)
