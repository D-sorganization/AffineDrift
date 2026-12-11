"""Numerical invariants for shaft-flex and zero-gravity counterfactuals.

These checks pin the counterfactual decomposition used by the v2 bundle work
(#5911): removing gravity may only remove the gravitational load, and the
flexible-shaft preload energy must agree with the assembled modal stiffness.
"""

from __future__ import annotations

import numpy as np
import pytest

from src.affine_control.golf_model import GRAVITY_M_S2, GolfModel

MODEL = GolfModel()
CONFIGURATIONS = (
    np.array([0.3, -0.7, 1.1]),
    np.array([-1.2, 0.4, -0.9]),
)
RATES = np.array([1.5, -2.0, 0.7])


def _kinetic_energy(q: np.ndarray, qd: np.ndarray) -> float:
    return float(0.5 * qd @ MODEL.rigid_mass_matrix(q) @ qd)


def _mechanical_energy(q: np.ndarray, qd: np.ndarray, gravity: float) -> float:
    return _kinetic_energy(q, qd) + MODEL.potential_energy(q, gravity)


def test_zero_gravity_counterfactual_from_rest_stays_at_rest() -> None:
    """Without gravity or applied torque a resting state cannot start moving."""
    q0 = CONFIGURATIONS[0]
    trajectory = MODEL.ztcf_trajectory(q0, np.zeros(3), duration=0.2, steps=100, gravity=0.0)
    for _, q, qd, speed in trajectory:
        np.testing.assert_array_equal(q, q0)
        np.testing.assert_array_equal(qd, np.zeros(3))
        assert speed == 0.0


def test_zero_gravity_counterfactual_conserves_kinetic_energy() -> None:
    """The unforced zero-gravity branch trades no energy with any potential."""
    q0, qd0 = CONFIGURATIONS[0], RATES
    trajectory = MODEL.ztcf_trajectory(q0, qd0, duration=0.2, steps=200, gravity=0.0)
    energies = np.array([_kinetic_energy(q, qd) for _, q, qd, _ in trajectory])
    assert energies[0] > 0.0
    assert np.ptp(energies) <= 1e-9 * energies[0]


@pytest.mark.parametrize("q0", CONFIGURATIONS)
def test_gravity_counterfactual_conserves_total_mechanical_energy(q0: np.ndarray) -> None:
    """Retaining gravity keeps the conservative rollout on one energy level."""
    trajectory = MODEL.ztcf_trajectory(q0, np.zeros(3), duration=0.25, steps=250)
    energies = np.array([_mechanical_energy(q, qd, GRAVITY_M_S2) for _, q, qd, _ in trajectory])
    assert np.ptp(energies) <= 1e-9 * max(1.0, abs(energies[0]))
    final_potential = MODEL.potential_energy(trajectory[-1][1], GRAVITY_M_S2)
    assert final_potential < MODEL.potential_energy(q0, GRAVITY_M_S2)


def test_gravity_only_acceleration_is_a_pure_configuration_load() -> None:
    """The gravity branch adds ``-M^-1 dV/dq`` and nothing velocity-dependent."""
    for q0 in CONFIGURATIONS:
        loaded = MODEL.drift_acceleration(q0, RATES, GRAVITY_M_S2) - MODEL.drift_acceleration(
            q0, RATES, 0.0
        )
        expected = -np.linalg.solve(
            MODEL.rigid_mass_matrix(q0), MODEL.gravity_torque(q0, GRAVITY_M_S2)
        )
        np.testing.assert_allclose(loaded, expected, atol=1e-12)
        at_rest = MODEL.drift_acceleration(
            q0, np.zeros(3), GRAVITY_M_S2
        ) - MODEL.drift_acceleration(q0, np.zeros(3), 0.0)
        np.testing.assert_allclose(loaded, at_rest, atol=1e-12)


def test_shaft_flex_preload_energy_matches_the_modal_stiffness() -> None:
    """The modal preload is ``eta' K eta / 2`` with gradient ``K eta``."""
    eta = np.array([2e-3, -1e-3])
    stiffness = MODEL.modal_stiffness(samples=2001)
    energy = MODEL.modal_potential_energy(eta, samples=2001)
    assert energy == pytest.approx(0.5 * eta @ stiffness @ eta, rel=1e-12)
    assert energy > 0.0
    assert MODEL.modal_potential_energy(np.zeros(2), samples=2001) == 0.0

    step = 1e-6
    gradient = np.array(
        [
            (
                MODEL.modal_potential_energy(eta + step * axis, samples=2001)
                - MODEL.modal_potential_energy(eta - step * axis, samples=2001)
            )
            / (2.0 * step)
            for axis in np.eye(2)
        ]
    )
    np.testing.assert_allclose(gradient, stiffness @ eta, rtol=1e-6, atol=1e-9)


def test_shaft_flex_mass_blocks_are_symmetric_positive_definite() -> None:
    """The assembled inertia and its Schur complement stay valid mass matrices."""
    q0 = CONFIGURATIONS[1]
    full = MODEL.full_mass_matrix(q0, samples=801)
    np.testing.assert_allclose(full, full.T, atol=1e-12)
    assert np.linalg.eigvalsh(full).min() > 0.0

    schur = MODEL.schur_complement(q0, samples=801)
    m_qq = MODEL.rigid_mass_matrix(q0) + MODEL.shaft_rigid_mass_matrix(q0, samples=801)
    m_qeta, m_etaeta = MODEL.shaft_blocks(q0, samples=801)
    expected = m_qq - m_qeta @ np.linalg.solve(m_etaeta, m_qeta.T)
    np.testing.assert_allclose(schur, expected, atol=1e-12)
    np.testing.assert_allclose(schur, schur.T, atol=1e-12)
    assert np.linalg.eigvalsh(schur).min() > 0.0
