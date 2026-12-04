import pytest

from src.tools.tgm_review import ch15_focus as m


def test_chua_intervals_contain_estimates():
    for name, (g, lo, hi) in m.CHUA_2021.items():
        assert lo < g < hi, name


def test_bias_corrected_estimates_fall_below_chua_intervals():
    for name, g in m.MCKAY_2024.items():
        assert g < m.CHUA_2021[name][1], name


def test_shrinkage_for_performance():
    assert m.shrinkage("Performance") == pytest.approx(0.254, abs=1e-3)


def test_figure_written(tmp_path):
    assert m.plot_focus_forest(tmp_path / "a.png").exists()


def test_probability_of_superiority():
    assert m.prob_superiority(0.0) == pytest.approx(0.5)
    assert m.prob_superiority(0.26) == pytest.approx(0.573, abs=1e-3)


def test_significance_filter_inflates_a_null_effect():
    mean_g, threshold = m.published_mean_under_null(20)
    assert threshold == pytest.approx(0.62, abs=0.01)
    assert mean_g == pytest.approx(0.74, abs=0.01)
