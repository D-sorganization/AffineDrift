"""Red-first tests for the Phase 1b figures and models (chapters 1-8)."""

import numpy as np
import pytest

from src.tools.tgm_review import ch01_timeline as c1
from src.tools.tgm_review import ch02_ledger as c2
from src.tools.tgm_review import ch03_contact as c3
from src.tools.tgm_review import ch04_centrifugal as c4
from src.tools.tgm_review import ch05_accumulators as c5
from src.tools.tgm_review import ch06_lag as c6
from src.tools.tgm_review import ch07_hitting as c7
from src.tools.tgm_review import ch08_plane as c8


def test_strobe_frames_keep_segment_lengths():
    frames = c1.strobe_frames(0.02)
    assert len(frames) >= 8
    hub, wrist, head = frames[0]
    assert np.isclose(np.linalg.norm(np.subtract(wrist, hub)), 0.62)
    assert np.isclose(np.linalg.norm(np.subtract(head, wrist)), 1.12)


def test_pattern_count_and_screening_runs():
    assert c2.pattern_count(24, 2) == 2**24
    assert c2.screening_runs(24, 3) == 49
    with pytest.raises(ValueError):
        c2.pattern_count(0, 2)


def test_contact_model_matches_rigid_cor_and_coupling_is_negligible():
    free = c3.contact_impact(c3.ContactSetup(coupling_stiffness=0.0))
    vb_rigid, _ = c3.rigid_reference()
    assert abs(free["ball_speed"] - vb_rigid) / vb_rigid < 0.01
    assert 0.3e-3 < free["contact_time"] < 0.6e-3
    shaft = c3.contact_impact(c3.ContactSetup(coupling_stiffness=c3.SHAFT_STIFFNESS))
    assert abs(shaft["ball_speed"] - free["ball_speed"]) < 0.01
    rigid = c3.contact_impact(c3.ContactSetup(coupling_stiffness=1e9))
    assert rigid["ball_speed"] > free["ball_speed"] + 1.0


def test_frame_terms_show_euler_and_coriolis_matter():
    terms = c4.rotating_frame_terms()
    peak_cf = terms["centrifugal"].max()
    assert terms["euler"].max() > 0.2 * peak_cf
    assert terms["coriolis"].max() > 0.2 * peak_cf


def test_sensitivity_tornado_written(tmp_path):
    assert c5.plot_sensitivity(tmp_path / "s.png").exists()


def test_cock_angle_histories():
    h = c6.cock_histories()
    assert set(h) == {"natural", "held", "wrist_torque"}
    nat = h["natural"]
    assert nat["cock_deg"][0] == pytest.approx(90.0)
    assert nat["cock_deg"][-1] < 30.0
    assert h["held"]["release_time"] > nat["release_time"]


def test_energy_share_is_a_continuum():
    levels, share, speed = c7.wrist_share_continuum()
    assert np.all(np.diff(share) > 0)
    assert np.all(np.diff(speed) > 0)
    assert np.max(np.diff(share)) < 0.1


def test_plane_rotation_moves_path_one_for_one_but_hinge_barely():
    base = c8.strike_after_shift(60.0, 0.0)
    assert base == pytest.approx(c8.attack_and_path(c8.BALL_X, c8.ARC_RADIUS, 60.0))
    hinged = c8.strike_after_shift(50.0, 0.0)
    assert abs(hinged[1] - base[1]) < 0.5
    turned = c8.strike_after_shift(60.0, 5.0)
    assert turned[1] - base[1] == pytest.approx(5.0, abs=0.05)
    assert turned[0] == pytest.approx(base[0], abs=0.05)
    with pytest.raises(ValueError):
        c8.strike_after_shift(60.0, 60.0)


@pytest.mark.parametrize(
    "fn",
    [
        c1.plot_strobe,
        c2.plot_pattern_count,
        c3.plot_contact,
        c4.plot_frame_terms,
        c6.plot_cock_angle,
        c7.plot_continuum,
        c8.plot_plane_rotation,
    ],
)
def test_new_figures_written(fn, tmp_path):
    assert fn(tmp_path / "f.png").exists()


def test_contracts_reject_bad_inputs():
    from src.tools.tgm_review import ch03_newton, dp_model
    from src.tools.tgm_review._style import png_path

    with pytest.raises(ValueError):
        dp_model.DPParams(arm_length=-1.0)
    with pytest.raises(ValueError):
        dp_model.Controls(t_max=0.0)
    with pytest.raises(ValueError):
        ch03_newton.impact_1d(0.2, 0.0459, 1.5, 40.0)
    with pytest.raises(ValueError):
        png_path("figure.jpg")


def test_ch06_verdicts_hold_across_sensitivity_cases():
    rows = c6.verdict_sensitivity()
    assert len(rows) == 10
    for r in rows:
        assert r["omega_ratio"] > 2.0  # never 'same RPM'
        assert r["held_penalty"] > 0.0  # holding 110 ms longer always costs speed
        assert r["torque_gain"] > 0.0  # +10 N m after release always helps


def test_ch06_worked_example_terms_sum():
    w = c6.holding_torque_terms(0.0)
    assert w["total"] == pytest.approx(w["inertial"] + w["velocity"] + w["gravity"])
    assert w["velocity"] == pytest.approx(0.0, abs=1e-9)


def test_ch07_pull_dominates_and_mixing_holds_across_cases():
    rows = c7.partition_sensitivity()
    assert len(rows) == 10
    for r in rows:
        assert r["pull_share_swing"] > 0.5
        assert r["pull_share_hit"] < r["pull_share_swing"]
        assert r["couple_share_swing"] > 0.0  # even a pure swing needs a hand couple
        assert abs(r["balance_error"]) < 0.01


def test_kelley_total_equivalent_variations():
    v = c2.equivalent_variations(c2.KELLEY_STATED_TOTAL, 24)
    assert 5.0 < v < 6.0
    assert c2.pattern_count(24, 5) < c2.KELLEY_STATED_TOTAL < c2.pattern_count(24, 6)


def test_ch04_tension_grows_to_impact_in_every_case():
    from src.tools.tgm_review import ch04_centrifugal as c4

    rows = c4.tension_growth_sensitivity()
    assert len(rows) == 10
    assert min(r["growth"] for r in rows) > 3.5
    assert all(r["peak_before_impact_ms"] < 1.0 for r in rows)


def test_ch04_tension_growth_rejects_empty_cases():
    from src.tools.tgm_review import ch04_centrifugal as c4

    with pytest.raises(ValueError):
        c4.tension_growth_sensitivity(cases=())
