"""Failing-first TDD & DbC tests for off-plane angular momentum transfer (#6118)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from src.affine_control.off_plane_angular_momentum import (
    UniversalJointParams,
    cardan_speed_ratio,
    decompose_off_plane_momentum,
    geometric_projection_loss,
    integrate_universal_joint_rk4,
    quantify_bend_angle_sweep,
)
from src.tools.wrist_universal_joint.torque_calculator import (
    universal_joint_transmission_ratio,
)


def test_transmission_parity_with_tools_universal_joint_lab() -> None:
    """Cardan ratio and power conservation match the Tools Universal-Joint Lab."""
    delta_rad = math.radians(30.0)
    for phi_rad in np.linspace(0.0, 2.0 * math.pi, 13):
        omega_ratio, tau_ratio = universal_joint_transmission_ratio(
            phi_rad=float(phi_rad), delta_rad=delta_rad
        )
        assert omega_ratio * tau_ratio == pytest.approx(1.0, rel=0.0, abs=1e-12)
        assert math.cos(delta_rad) - 1e-12 <= omega_ratio <= 1.0 / math.cos(delta_rad) + 1e-12


def test_off_plane_momentum_decomposition() -> None:
    """Output angular momentum splits into parallel (cos) and off-plane (sin) parts."""
    delta_rad = math.radians(30.0)
    i_out = 0.08
    omega_out = 10.0
    decomp = decompose_off_plane_momentum(i_out=i_out, omega_out=omega_out, delta_rad=delta_rad)
    assert decomp.l_total == pytest.approx(i_out * omega_out, rel=1e-12)
    assert decomp.l_parallel == pytest.approx(i_out * omega_out * math.cos(delta_rad), rel=1e-12)
    assert decomp.l_off_plane == pytest.approx(i_out * omega_out * math.sin(delta_rad), rel=1e-12)
    assert math.hypot(decomp.l_parallel, decomp.l_off_plane) == pytest.approx(
        decomp.l_total, rel=1e-12
    )


@pytest.mark.parametrize(
    ("angle_deg", "expected_loss_frac"),
    [(0.0, 0.0), (30.0, 0.25), (45.0, 0.5)],
)
def test_geometric_projection_loss_matches_sin_squared(
    angle_deg: float, expected_loss_frac: float
) -> None:
    """Inelastic projection onto a non-coplanar axis loses T_0 * sin^2(delta)."""
    loss = geometric_projection_loss(
        i_proximal=0.05, omega_0=12.0, delta_rad=math.radians(angle_deg)
    )
    assert loss.loss_fraction == pytest.approx(expected_loss_frac, rel=0.0, abs=1e-12)
    assert loss.t_initial - loss.t_retained == pytest.approx(loss.t_lost, rel=1e-12)
    assert loss.l_absorbed_off_plane == pytest.approx(
        0.05 * 12.0 * math.sin(math.radians(angle_deg)), rel=1e-12
    )


def test_independent_rk4_conserves_energy_when_undamped() -> None:
    """Independent RK4 integration of Euler-Lagrange dynamics conserves T + V."""
    params = UniversalJointParams(
        i_in=0.02,
        i_out=0.08,
        delta_rad=math.radians(35.0),
        c_out=0.0,
        m_pendulum_kg=0.4,
        g_l_m2=0.3,
    )
    res = integrate_universal_joint_rk4(
        params=params, phi0=0.25, omega0=8.0, tau_in_fn=lambda _t, _phi, _w: 0.0, t_end=0.5, dt=5e-4
    )
    e_total = res.kinetic_energy + res.potential_energy
    rel_drift = float(np.max(np.abs(e_total - e_total[0]))) / max(abs(float(e_total[0])), 1e-12)
    assert rel_drift < 1e-8
    assert res.e_dissipated == pytest.approx(0.0, abs=1e-12)


def test_independent_rk4_closes_damped_energy_ledger_and_quantifies_losses() -> None:
    """Driven damped RK4 integration closes T + V - W_in + E_diss = E_0."""
    params = UniversalJointParams(
        i_in=0.02,
        i_out=0.08,
        delta_rad=math.radians(30.0),
        c_out=0.05,
        m_pendulum_kg=0.4,
        g_l_m2=0.3,
    )
    res = integrate_universal_joint_rk4(
        params=params,
        phi0=0.0,
        omega0=5.0,
        tau_in_fn=lambda t, _phi, _w: 1.5 * math.sin(4.0 * t),
        t_end=0.4,
        dt=2e-4,
    )
    e_total = res.kinetic_energy + res.potential_energy
    delta_e = float(e_total[-1] - e_total[0])
    residual = abs(delta_e - (res.w_input - res.e_dissipated))
    assert residual / max(abs(res.w_input), abs(res.e_dissipated), 1.0) < 1e-7
    assert res.e_dissipated > 0.0


def test_bend_angle_sweep_quantifies_increasing_losses_and_ripple() -> None:
    """Larger shaft bend angles increase off-plane momentum, ripple, and projection loss."""
    rows = quantify_bend_angle_sweep(
        angles_deg=(0.0, 15.0, 30.0, 45.0), i_in=0.02, i_out=0.08, omega0=10.0
    )
    assert [r.angle_deg for r in rows] == [0.0, 15.0, 30.0, 45.0]
    assert rows[0].projection_loss_frac == pytest.approx(0.0, abs=1e-12)
    assert rows[2].projection_loss_frac == pytest.approx(0.25, abs=1e-12)
    assert all(
        rows[i].peak_off_plane_momentum < rows[i + 1].peak_off_plane_momentum
        for i in range(len(rows) - 1)
    )
    assert all(rows[i].speed_ripple < rows[i + 1].speed_ripple for i in range(len(rows) - 1))


def test_dbc_preconditions_reject_invalid_inputs() -> None:
    """Invalid bend angles, non-positive inertias, and negative damping fail closed."""
    with pytest.raises(ValueError, match="delta_rad"):
        UniversalJointParams(i_in=0.02, i_out=0.08, delta_rad=math.radians(90.0))
    with pytest.raises(ValueError, match="i_in"):
        UniversalJointParams(i_in=0.0, i_out=0.08, delta_rad=0.2)
    with pytest.raises(ValueError, match="c_out"):
        UniversalJointParams(i_in=0.02, i_out=0.08, delta_rad=0.2, c_out=-0.1)
    with pytest.raises(ValueError, match="omega_0"):
        geometric_projection_loss(i_proximal=0.05, omega_0=float("nan"), delta_rad=0.2)


def test_local_cardan_ratio_matches_tools_lab_across_bends() -> None:
    """The local ratio (no src.tools import) equals the Tools lab for every bend and phase."""
    for deg in (0.0, 15.0, 30.0, 45.0, 60.0):
        delta_rad = math.radians(deg)
        for phi_rad in np.linspace(0.0, 2.0 * math.pi, 25):
            expected, _ = universal_joint_transmission_ratio(
                phi_rad=float(phi_rad), delta_rad=delta_rad
            )
            assert cardan_speed_ratio(float(phi_rad), delta_rad) == pytest.approx(
                expected, rel=1e-12, abs=1e-12
            )


def test_local_cardan_ratio_rejects_non_finite_angles() -> None:
    with pytest.raises(ValueError):
        cardan_speed_ratio(float("nan"), 0.3)
