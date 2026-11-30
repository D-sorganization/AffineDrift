import numpy as np
import pytest

from src.tools.tgm_review import ch12_body as m


def test_fixed_hub_bottoms_at_ball():
    run = m.strike(0.0, 0.0)
    assert abs(run["height_error_cm"]) < 0.3
    assert abs(run["low_point_cm"]) < 1.0


def test_vertical_hub_drop_gives_equal_fat_strike():
    run = m.strike(0.0, -0.02)
    assert run["height_error_cm"] == pytest.approx(-2.0, abs=0.3)


def test_forward_shift_moves_low_point_forward_and_steepens_attack():
    base = m.strike(0.0, 0.0)
    fwd = m.strike(0.05, 0.0)
    assert fwd["low_point_cm"] - base["low_point_cm"] > 3.0
    assert fwd["attack_deg"] < base["attack_deg"]


def test_ramp_starts_at_rest_and_ends_at_target():
    t = np.linspace(0.0, 0.25, 6)
    shift = m.hub_ramp(t, 0.25, 0.05)
    assert shift[0] == 0.0 and shift[-1] == pytest.approx(0.05)


def test_figures_written(tmp_path):
    assert m.plot_hub_paths(tmp_path / "a.png").exists()
    assert m.plot_hub_sensitivity(tmp_path / "b.png").exists()
