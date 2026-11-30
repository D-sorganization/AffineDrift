from src.tools.tgm_review import ch04_centrifugal as m


def test_tension_dominates_near_impact(tmp_path):
    r = m.grip_force_summary()
    assert r["peak_tension"] > 5 * r["peak_abs_tangential_late"]
    assert m.plot_grip_force(tmp_path / "g.png").exists()


def test_inward_pull_increases_speed(tmp_path):
    base, pulled = m.inward_pull_speeds()
    assert pulled > base
    assert m.plot_inward_pull(tmp_path / "p.png").exists()


def test_centrifugal_term_zero_in_inertial_work():
    assert abs(m.fictitious_force_work_inertial()) < 1e-9
