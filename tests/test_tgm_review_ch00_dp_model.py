"""Red-first tests for the shared planar double-pendulum model."""

import numpy as np

from src.tools.tgm_review import dp_model as dp


def test_energy_conserved_without_torque_or_gravity():
    p = dp.DPParams(g_plane=0.0)
    out = dp.simulate(p, 0.0, dp.Controls(release_time=0.0, t_max=0.3, stop_at_impact=False))
    e = out["kinetic"] + out["potential"]
    assert np.max(np.abs(e - e[0])) < 1e-6 * max(1.0, abs(e[0]) + 1.0)


def test_work_energy_balance_with_constant_torque():
    p = dp.DPParams()
    out = dp.simulate(p, 100.0, dp.Controls(release_time=0.05))
    work = np.trapezoid(out["shoulder_power"] + out["wrist_power"], out["t"])
    de = (out["kinetic"][-1] + out["potential"][-1]) - (out["kinetic"][0] + out["potential"][0])
    assert abs(work - de) / abs(de) < 2e-3


def test_baseline_clubhead_speed_is_realistic():
    out = dp.simulate(dp.DPParams(), dp.BASELINE_TORQUE)
    assert 38.0 < out["impact_speed"] < 52.0


def test_uniform_base_acceleration_equals_gravity_field():
    p_g = dp.DPParams(g_plane=5.0)
    p_a = dp.DPParams(g_plane=0.0)
    a = dp.simulate(p_g, 80.0, dp.Controls(release_time=0.1))
    b = dp.simulate(p_a, 80.0, dp.Controls(release_time=0.1, hub_accel=lambda t: (0.0, 5.0)))
    assert abs(a["impact_speed_rel_hub"] - b["impact_speed_rel_hub"]) < 1e-3


def test_grip_force_balances_club_dynamics():
    out = dp.simulate(dp.DPParams(), dp.BASELINE_TORQUE)
    assert out["grip_radial"][-1] < 0.0  # hands pull the club inward (tension) near impact
