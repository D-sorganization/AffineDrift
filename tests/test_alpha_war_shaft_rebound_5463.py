"""Tests for separating assumed shaft-rebound loads from model results (#5463)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from src.alpha_war.shaft_rebound_separation import (
    BANNED_OVERCLAIM_TOKENS,
    STUDY6_THREE_LINK_SNAPSHOT,
    build_table_7_10_decomposition,
    compute_grip_wrench_balance,
    derive_cantilever_rebound_loads,
    load_study6_snapshot_from_json,
    render_study6_summary_markdown,
    separate_shaft_rebound_from_model,
)


def test_separates_hypothetical_465n_example_from_3link_model_results() -> None:
    """Assumed 11 deg / 465 N / +10 N*m example must not be conflated with 3-link output."""
    bundle = separate_shaft_rebound_from_model(STUDY6_THREE_LINK_SNAPSHOT)

    assert bundle.model_rollout.source_commit == "7913da98"
    assert bundle.model_rollout.shaft_deflection_deg == pytest.approx(-3.57917292, rel=1e-6)
    assert bundle.model_rollout.shaft_elastic_moment_nm == pytest.approx(4.99746816, rel=1e-6)
    assert bundle.model_rollout.shaft_interface_force_norm_n == pytest.approx(56.37089719, rel=1e-6)
    assert bundle.model_rollout.interface_quantity_kind == "euclidean_force_norm"

    example = bundle.hypothetical_rebound_example
    assert example.classification == "hypothetical_independent_example"
    assert example.causal_or_population_inference is False
    assert example.lead_deflection_deg == pytest.approx(11.0)
    assert example.opposed_hand_force_n == pytest.approx(465.0)
    assert example.net_equivalent_grip_couple_nm == pytest.approx(-25.433, rel=1e-6)


def test_cantilever_beam_derivation_load_cases_and_uncertainty() -> None:
    """Beam derivation must match load-case formula and record uncertainty source."""
    tip_pt = derive_cantilever_rebound_loads(
        flexural_rigidity_nm2=45.0,
        effective_length_m=1.05,
        grip_separation_m=0.0762,
        lead_deflection_deg=11.0,
        load_case="cantilever_tip_point_load",
        ei_uncertainty_frac=0.10,
    )
    theta_rad = math.radians(11.0)
    expected_m = 2.0 * 45.0 * theta_rad / 1.05
    expected_f = expected_m / 0.0762

    assert tip_pt.bending_moment_nm == pytest.approx(expected_m, rel=1e-9)
    assert tip_pt.opposed_hand_force_n == pytest.approx(expected_f, rel=1e-9)
    assert tip_pt.opposed_hand_force_uncertainty_n == pytest.approx(0.10 * expected_f, rel=1e-9)
    assert "cantilever_tip_point_load" in tip_pt.boundary_conditions
    assert tip_pt.ei_uncertainty_source == "parametric_sensitivity_assumption"

    unif = derive_cantilever_rebound_loads(
        flexural_rigidity_nm2=45.0,
        effective_length_m=1.05,
        grip_separation_m=0.0762,
        lead_deflection_deg=11.0,
        load_case="cantilever_uniform_moment",
    )
    assert unif.bending_moment_nm == pytest.approx(45.0 * theta_rad / 1.05, rel=1e-9)

    with pytest.raises(ValueError, match="Unsupported load_case"):
        derive_cantilever_rebound_loads(
            flexural_rigidity_nm2=45.0,
            effective_length_m=1.05,
            grip_separation_m=0.0762,
            lead_deflection_deg=11.0,
            load_case="invalid_case",
        )


def test_same_body_action_reaction_conventions_and_double_count_guard() -> None:
    """Sum only same-body torques and reject double-counting."""
    bal = compute_grip_wrench_balance(
        shaft_rebound_on_hands_nm=-35.433,
        active_wrist_on_club_nm=10.0,
        includes_rebound_in_net_wrench=False,
    )
    assert bal.shaft_on_hands_couple_nm == pytest.approx(-35.433)
    assert bal.hands_on_shaft_reaction_nm == pytest.approx(35.433)
    assert bal.club_on_hands_active_reaction_nm == pytest.approx(-10.0)
    assert bal.net_on_club_couple_nm == pytest.approx(45.433, rel=1e-6)
    assert bal.net_on_hands_couple_nm == pytest.approx(-45.433, rel=1e-6)

    with pytest.raises(ValueError, match="double-counting"):
        compute_grip_wrench_balance(
            shaft_rebound_on_hands_nm=-35.433,
            active_wrist_on_club_nm=10.0,
            includes_rebound_in_net_wrench=True,
        )


def test_table_7_10_recovers_independent_totals_and_json_loader(tmp_path: Path) -> None:
    """Table 7.10 must match stored independent totals (flex 24.771, rigid 25.013)."""
    table = build_table_7_10_decomposition(STUDY6_THREE_LINK_SNAPSHOT)

    assert sum(table.flexible_contributions_rad_s2.values()) == pytest.approx(24.7714489, rel=1e-6)
    assert sum(table.rigid_contributions_rad_s2.values()) == pytest.approx(25.0126463, rel=1e-6)
    assert (table.flexible_total_accel_rad_s2 - table.rigid_total_accel_rad_s2) == pytest.approx(
        -0.2411974, rel=1e-5
    )
    assert table.force_metric_label == "Shaft interface force norm ||F_interface|| (N)"

    s = STUDY6_THREE_LINK_SNAPSHOT
    sample_json = tmp_path / "alpha_war_calculations.json"
    study6_payload = {
        "sample_time_s": s.sample_time_s,
        "shaft_deflection_deg": s.shaft_deflection_deg,
        "shaft_elastic_moment_nm": s.shaft_elastic_moment_nm,
        "shaft_damping_moment_nm": s.shaft_damping_moment_nm,
        "shaft_interface_force_norm_n": s.shaft_interface_force_norm_n,
        "distal_angular_accel_contributions_flexible_rad_s2": {
            **s.flexible_contributions_rad_s2,
            "total": s.flexible_total_accel_rad_s2,
        },
        "distal_angular_accel_contributions_rigid_rad_s2": {
            **s.rigid_contributions_rad_s2,
            "total": s.rigid_total_accel_rad_s2,
        },
        "rigid_wrist_angle_at_same_time_rad": s.rigid_wrist_angle_rad,
        "flexible_wrist_angle_at_same_time_rad": s.flexible_wrist_angle_rad,
    }
    sample_json.write_text(
        json.dumps(
            {
                "study_6_shaft_flex_contribution": {
                    "upstream_drift_matched_3link_study": study6_payload
                }
            }
        ),
        encoding="utf-8",
    )
    loaded = load_study6_snapshot_from_json(sample_json, source_commit="7913da98")
    assert loaded.rigid_total_accel_rad_s2 == pytest.approx(25.0126463, rel=1e-6)


def test_rendered_summary_removes_banned_overclaim_tokens() -> None:
    """Summary text must not contain unsupported guaranteeing/overpowers/universal claims."""
    bundle = separate_shaft_rebound_from_model(STUDY6_THREE_LINK_SNAPSHOT)
    md = render_study6_summary_markdown(bundle)
    lowered = md.lower()
    for token in BANNED_OVERCLAIM_TOKENS:
        assert token not in lowered
    assert "hypothetical" in lowered
    assert "euclidean norm" in lowered
