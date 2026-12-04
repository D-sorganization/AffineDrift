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


def test_club_angular_momentum_change_equals_external_impulse():
    d = m.club_angular_impulse()
    assert abs(d["residual"]) < 1e-3 * abs(d["change"])
    assert abs(d["terms"]["grip"]) > abs(d["terms"]["couple"]) > abs(d["terms"]["gravity"])


def test_peak_order_does_not_identify_the_impulse():
    couples = [m.club_angular_impulse(w)["terms"]["couple"] for w in (-10.0, 20.0)]
    assert all(m.segment_peak_order(w) for w in (-10.0, 20.0))
    assert abs(couples[1] - couples[0]) > 1.0
