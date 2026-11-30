import numpy as np

from src.tools.tgm_review import ch14_catalog as m


def test_twenty_four_components_sum_to_kelleys_total():
    assert len(m.COMPONENTS) == 24
    assert all(count >= 1 for _, _, count in m.COMPONENTS)
    assert sum(count for _, _, count in m.COMPONENTS) == m.KELLEY_TOTAL_VARIATIONS == 144


def test_pattern_count_is_exact_product():
    assert m.pattern_count() == 446_512_500_000_000_000
    assert 17.6 < m.log10_pattern_count() < 17.7


def test_combination_count_matches_kelley_pressure_points():
    assert m.subset_count(4) == 15  # 4 singles + 6 pairs + 4 triples + 1 four


def test_null_space_motion_leaves_clubhead_velocity_unchanged():
    q = m.IMPACT_POSTURE
    jac = m.planar_jacobian(q)
    base = m.joint_rates_for(44.5, 0.0)
    other = m.joint_rates_for(44.5, 5.0)
    assert np.allclose(jac @ base, jac @ other, atol=1e-9)
    assert not np.allclose(base, other)


def test_figures_written(tmp_path):
    assert m.plot_catalog(tmp_path / "a.png").exists()
    assert m.plot_redundancy(tmp_path / "b.png").exists()
