import pytest

from src.tools.tgm_review import ch13_timing as m


def test_without_gravity_relative_timing_is_invariant():
    slow = m.tempo_run(0.25, gravity=False)
    fast = m.tempo_run(1.0, gravity=False)
    assert slow["release_fraction"] == pytest.approx(fast["release_fraction"], abs=2e-3)
    assert slow["downswing_s"] == pytest.approx(2.0 * fast["downswing_s"], rel=1e-2)
    assert slow["impact_speed"] == pytest.approx(0.5 * fast["impact_speed"], rel=1e-2)


def test_gravity_breaks_invariance_most_at_slow_tempo():
    d_slow = abs(
        m.tempo_run(0.25)["release_fraction"] - m.tempo_run(0.25, False)["release_fraction"]
    )
    d_fast = abs(m.tempo_run(1.0)["release_fraction"] - m.tempo_run(1.0, False)["release_fraction"])
    assert d_slow > d_fast


def test_shaft_rate_near_impact_about_two_degrees_per_ms():
    rate = m.shaft_deg_per_ms()
    assert 1.5 < rate < 2.5


def test_figures_written(tmp_path):
    assert m.plot_tempo_scaling(tmp_path / "a.png").exists()
    assert m.plot_timing_window(tmp_path / "b.png").exists()
