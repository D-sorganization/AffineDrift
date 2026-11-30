import numpy as np

from src.tools.tgm_review import ch08_plane as m


def test_in_plane_shaft_hits_plane_line_exactly():
    assert m.miss_distance(np.radians(40), hub_offset=0.0) < 1e-12


def test_offset_hub_misses(tmp_path):
    assert m.miss_distance(np.radians(40), hub_offset=0.05) > 0.01
    assert m.plot_miss_distance(tmp_path / "m.png").exists()


def test_attack_and_path_signs(tmp_path):
    a, p = m.attack_and_path(x=-0.05, radius=1.6, plane_deg=60)
    assert a < 0 and p > 0  # before low point: descending and in-to-out
    a2, p2 = m.attack_and_path(x=0.05, radius=1.6, plane_deg=60)
    assert a2 > 0 and p2 < 0
    assert m.plot_attack_path(tmp_path / "ap.png").exists()
