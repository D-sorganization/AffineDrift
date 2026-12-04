import numpy as np
import pytest

from src.tools.tgm_review import ch09_wrist as m


def test_contact_rotation_is_rate_times_time():
    assert m.rotation_during_contact(2000.0, 0.45e-3) == pytest.approx(0.9)
    assert m.rotation_during_contact(0.0, 0.45e-3) == 0.0


def test_model_club_rotation_rate_is_from_shared_model():
    rate = m.model_club_rate_deg_s()
    assert 1000.0 < rate < 4000.0


def test_wrist_decomposition_vertical_hand_changes_only_loft():
    loft, face = m.wrist_effect(extension_deg=10.0, forearm_rotation_deg=0.0)
    assert loft == pytest.approx(10.0)
    assert face == pytest.approx(0.0, abs=1e-12)


def test_wrist_decomposition_turned_hand_splits_effect():
    loft, face = m.wrist_effect(extension_deg=10.0, forearm_rotation_deg=90.0)
    assert loft == pytest.approx(0.0, abs=1e-12)
    assert abs(face) == pytest.approx(10.0)
    loft45, face45 = m.wrist_effect(10.0, 45.0)
    assert np.hypot(loft45, face45) == pytest.approx(10.0)


def test_start_line_shift_uses_face_weight():
    assert m.start_line_shift(face_change_deg=1.0, face_weight=0.76) == pytest.approx(0.76)


def test_figures_written(tmp_path):
    assert m.plot_contact_rotation(tmp_path / "a.png").exists()
    assert m.plot_wrist_decomposition(tmp_path / "b.png").exists()
