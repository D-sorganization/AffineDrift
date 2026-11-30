import pytest

from src.tools.tgm_review import ch10_impact as m


def test_collinear_impact_conserves_momentum_and_cor():
    cfg = m.ImpactConfig()
    vb, vh = m.collinear(cfg)
    assert cfg.head_mass * cfg.head_speed == pytest.approx(cfg.head_mass * vh + cfg.ball_mass * vb)
    assert (vb - vh) / cfg.head_speed == pytest.approx(cfg.cor)
    assert vh < cfg.head_speed  # the head must slow down


def test_kv_contact_matches_rigid_body_result():
    cfg = m.ImpactConfig()
    run = m.kv_impact(cfg)
    vb, _vh = m.collinear(cfg)
    assert run["v_ball"][-1] == pytest.approx(vb, rel=0.02)
    assert run["contact_time"] == pytest.approx(cfg.contact_s, rel=0.05)
    assert run["v_head"][-1] < run["v_head"][0]


def test_head_push_during_contact_is_negligible():
    cfg = m.ImpactConfig()
    gain = m.ball_speed_gain_percent(cfg, head_force=500.0)
    assert 0.0 < gain < 2.0


def test_shaft_force_bound_is_tiny_fraction_of_contact_force():
    cfg = m.ImpactConfig()
    ratio = m.shaft_to_contact_force_ratio(cfg, bending_stiffness=5.0)
    assert 0.0 < ratio < 0.02


def test_flexural_length_grows_with_stiffness():
    assert m.flexural_length(8.0, 0.06, 0.45e-3) > m.flexural_length(2.0, 0.06, 0.45e-3)


def test_oblique_impact_reasonable_driver_and_iron():
    drv = m.oblique_impact(10.5, m.ImpactConfig())
    assert 0.75 < drv["launch_deg"] / 10.5 < 0.9
    assert 1500 < drv["spin_rpm"] < 4000
    iron = m.oblique_impact(34.0, m.ImpactConfig(head_speed=38.0))
    assert iron["spin_rpm"] > drv["spin_rpm"]


def test_energy_partition_sums_to_one():
    out = m.oblique_impact(30.0, m.ImpactConfig())
    total = out["ball_trans"] + out["ball_spin"] + out["head_after"] + out["loss"]
    assert total == pytest.approx(1.0)
    assert out["loss"] > 0


def test_figures_written(tmp_path):
    assert m.plot_impact_trace(tmp_path / "a.png").exists()
    assert m.plot_shaft_bound(tmp_path / "b.png").exists()
    assert m.plot_energy_partition(tmp_path / "c.png").exists()
    assert m.plot_launch_ratio(tmp_path / "d.png").exists()


def test_tension_stiffening_is_modest_and_keeps_shaft_share_small():
    cfg = m.ImpactConfig()
    gain = m.tension_stiffening(5.0, 250.0, cfg)
    assert 0.05 < gain < 0.5
    share = m.shaft_to_contact_force_ratio(cfg, 5.0) * (1.0 + gain)
    assert share < 0.006
    assert m.tension_stiffening(5.0, 0.0, cfg) == 0.0
