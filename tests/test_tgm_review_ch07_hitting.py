from src.tools.tgm_review import ch07_hitting as m


def test_energy_partition_sums_to_club_energy(tmp_path):
    r = m.energy_partition()
    assert (
        abs(r["radial"] + r["tangential"] + r["wrist"] + r["gravity"] - r["club_ke_gain"])
        < 1e-2 * r["club_ke_gain"]
    )
    assert m.plot_power_partition(tmp_path / "pp.png").exists()


def test_hitting_and_swinging_mix_in_every_case(tmp_path):
    rows = m.partition_comparison()
    assert [r["wrist_torque"] for r in rows] == list(m.HIT_LEVELS)
    for r in rows:
        assert r["radial"] > 0.5 * r["club_ke_gain"]  # pull always dominates
        assert r["wrist"] > 0.0  # a hand couple always contributes
    assert rows[-1]["wrist"] > rows[0]["wrist"]
    assert m.plot_hit_vs_swing(tmp_path / "hs.png").exists()


def test_clubhead_path_is_not_a_circle():
    r = m.clubhead_radius_range()
    assert r["max"] - r["min"] > 0.2
