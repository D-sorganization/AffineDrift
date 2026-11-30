import numpy as np

from src.tools.tgm_review import ch11_flight as m


def test_lift_zero_without_spin_and_grows_with_spin():
    cl0, cd0 = m.aero_coeffs(0.0, 1.5e5)
    cl1, _ = m.aero_coeffs(0.1, 1.5e5)
    cl2, _ = m.aero_coeffs(0.2, 1.5e5)
    assert cl0 == 0.0 and 0 < cl1 < cl2
    assert 0.15 < cd0 < 0.35


def test_no_spin_flight_is_smooth_and_short_not_erratic():
    run = m.simulate_flight(m.launch_backspin(70.0, 11.0, 0.0, 0.0))
    assert abs(run["lateral"]) < 1e-6  # no side force without spin in this model
    spun = m.simulate_flight(m.launch_backspin(70.0, 11.0, 2500.0, 0.0))
    assert spun["carry"] > run["carry"]
    assert spun["apex"] > run["apex"]


def test_topspin_gives_downforce_shorter_than_no_spin():
    top = m.simulate_flight(m.launch_backspin(70.0, 11.0, -1500.0, 0.0))
    flat = m.simulate_flight(m.launch_backspin(70.0, 11.0, 0.0, 0.0))
    assert top["carry"] < flat["carry"]


def test_open_face_to_path_curves_right():
    launch = m.launch_from_club(m.ClubDelivery(face_deg=2.0, path_deg=0.0))
    run = m.simulate_flight(launch)
    start = np.degrees(np.arctan2(launch.velocity[2], launch.velocity[0]))
    assert 0.0 < start < 2.0
    assert run["lateral"] > run["carry"] * np.tan(np.radians(start))


def test_face_weight_in_published_range_and_falls_with_loft():
    w_drv = m.face_weight(10.5)
    w_wedge = m.face_weight(50.0)
    assert 0.7 < w_drv < 0.9
    assert w_wedge < w_drv


def test_upward_attack_carries_further_for_driver():
    up, loft_up = m.best_carry_for_attack(3.0)
    down, loft_down = m.best_carry_for_attack(-3.0)
    assert up > down
    assert loft_up > loft_down


def test_figures_written(tmp_path):
    assert m.plot_spin_trajectories(tmp_path / "a.png").exists()
    assert m.plot_face_path(tmp_path / "b.png").exists()
    assert m.plot_face_weight(tmp_path / "c.png").exists()
    assert m.plot_attack_carry(tmp_path / "d.png").exists()


def test_wood_robot_point_is_below_player_7iron_mean():
    """Wood et al. 2018 Table 1: robot 7-iron 63 % sits below the player 7-iron mean of 69 %."""
    lo, mean, ci = m.WOOD_ROBOT_7IRON
    player = {name: val for name, _, val, _ in m.WOOD_HORIZONTAL}
    assert lo == 33.0 and ci == 0.04
    assert mean == 0.63 < player["7-iron"]
