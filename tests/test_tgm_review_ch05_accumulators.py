from src.tools.tgm_review import ch05_accumulators as m


def test_release_sweep_has_interior_optimum_or_natural_release(tmp_path):
    times, speeds = m.release_sweep()
    assert speeds.max() > speeds[0]
    assert m.plot_release_sweep(tmp_path / "r.png").exists()


def test_energy_transfers_arm_to_club(tmp_path):
    r = m.energy_flow_summary()
    assert r["arm_ke_at_impact"] < r["arm_ke_peak"]
    assert r["club_ke_fraction_at_impact"] > 0.5
    assert m.plot_energy_flow(tmp_path / "e.png").exists()
