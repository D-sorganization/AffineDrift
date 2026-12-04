import pytest

from src.tools.tgm_review import ch03_newton as m


def test_momentum_conserved_and_cor_definition():
    vb, vh = m.impact_1d(0.2, 0.0459, 0.83, 45.0)
    assert 0.2 * 45.0 == pytest.approx(0.2 * vh + 0.0459 * vb)
    assert (vb - vh) == pytest.approx(0.83 * 45.0)


def test_infinite_head_mass_limit():
    vb, vh = m.impact_1d(1e9, 0.0459, 0.83, 45.0)
    assert vb == pytest.approx(1.83 * 45.0, rel=1e-6)


def test_kelley_example_implied_mass_and_inconsistency():
    r = m.kelley_check()
    assert r["implied_cor"] == pytest.approx(0.70)
    assert r["implied_mass_ratio"] == pytest.approx(20.0 / 150.0)
    assert r["second_example_ball_speed_from_momentum"] > 300.0


def test_plots(tmp_path):
    assert m.plot_impact_mass(tmp_path / "a.png").exists()
    assert m.plot_kelley_check(tmp_path / "b.png").exists()


def test_grip_impulse_negligible_during_contact():
    r = m.grip_impulse_bound()
    assert r["mean_contact_force"] > 3000.0
    assert r["head_dv_from_grip"] < 0.02 * r["head_dv_from_ball"]
