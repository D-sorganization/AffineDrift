from src.tools.tgm_review import ch06_lag as m


def test_club_outspins_arm_at_impact(tmp_path):
    r = m.angular_speed_ratio()
    assert r > 1.5
    assert m.plot_angular_speeds(tmp_path / "w.png").exists()


def test_late_positive_wrist_torque_helps(tmp_path):
    levels, speeds = m.wrist_torque_sweep()
    assert speeds[list(levels).index(0.0)] < max(speeds)
    assert m.plot_wrist_torque(tmp_path / "t.png").exists()


def test_holding_lag_too_long_costs_speed():
    natural, held = m.held_lag_comparison()
    assert held < natural


def test_holding_torque_peak_falls_with_a_torque_ramp():
    step = m.holding_torque_peak(0.0)
    ramp = m.holding_torque_peak(0.05)
    assert abs(step["peak"] - 44.2) < 0.5 and step["peak_time"] == 0.0
    assert 30.0 < ramp["peak"] < step["peak"] and ramp["release_time"] > step["release_time"]


def test_no_downswing_reaches_impact_without_a_wrist_couple():
    z = m.zero_couple_counterfactual()
    assert z["n_feasible"] == 0
    assert sum(x["impact"] for x in z["runs"]) > 0
    assert z["baseline"]["max_cock"] > 115.0 and z["baseline"]["stop_torque"] > 0.0
