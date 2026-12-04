from src.tools.tgm_review import ch05_accumulators as m


def test_qualitative_results_survive_parameter_changes():
    rows = m.sensitivity()
    assert len(rows) >= 9
    for r in rows:
        assert r["natural_release"] is not None
        assert r["omega_ratio"] > 1.5
        assert r["tension_over_late_tangential"] > 5.0
        assert r["club_ke_fraction"] > 0.5


def test_drag_not_proportional_to_leading_acceleration_alone():
    r = m.drag_decomposition()
    # Late in the downswing the term from the club's own rotation dominates the term
    # proportional to the wrist's acceleration.
    assert r["rotation_share_at_impact"] > 0.5
    assert 0.0 <= r["accel_share_early"] <= 1.0
