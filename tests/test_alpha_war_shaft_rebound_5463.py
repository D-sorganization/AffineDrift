"""Tests for separating assumed shaft-rebound loads from model results (#5463)."""

from __future__ import annotations

import math

import pytest

from src.alpha_war.shaft_rebound_separation import (
    BANNED_OVERCLAIM_TOKENS,
    STUDY6_THREE_LINK_SNAPSHOT,
    build_table_7_10_decomposition,
    compute_grip_wrench_balance,
    derive_cantilever_rebound_loads,
    render_study6_summary_markdown,
    separate_shaft_rebound_from_model,
)


def test_separates_hypothetical_465n_example_from_3link_model_results() -> None:
    """Assumed 11 deg / 465 N / +10 N*m example must not be conflated with 3-link output."""
    bundle = separate_shaft_rebound_from_model(STUDY6_THREE_LINK_SNAPSHOT)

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
    assert example.opposed_hand_force_n != pytest.approx(
        bundle.model_rollout.shaft_interface_force_norm_n
    )


def test_cantilever_beam_derivation_reports_ei_geometry_and_uncertainty() -> None:
    """Mechanically complete beam derivation requires EI, L_eff, BCs, and uncertainty."""
    derived = derive_cantilever_rebound_loads(
        flexural_rigidity_nm2=45.0,
        effective_length_m=1.05,
        grip_separation_m=0.0762,
        lead_deflection_deg=11.0,
        active_wrist_torque_nm=10.0,
        ei_uncertainty_frac=0.10,
    )
    tip_deflection_rad = math.radians(11.0)
    expected_moment = 2.0 * 45.0 * tip_deflection_rad / 1.05
    expected_f_opp = expected_moment / 0.0762

    assert derived.flexural_rigidity_nm2 == pytest.approx(45.0)
    assert derived.effective_length_m == pytest.approx(1.05)
    assert derived.boundary_conditions == "clamped_proximal_grip_free_distal_tip"
    assert derived.bending_moment_nm == pytest.approx(expected_moment, rel=1e-9)
    assert derived.opposed_hand_force_n == pytest.approx(expected_f_opp, rel=1e-9)
    assert derived.opposed_hand_force_uncertainty_n == pytest.approx(
        0.10 * expected_f_opp, rel=1e-9
    )

    with pytest.raises(ValueError, match="flexural_rigidity_nm2"):
        derive_cantilever_rebound_loads(
            flexural_rigidity_nm2=0.0,
            effective_length_m=1.05,
            grip_separation_m=0.0762,
            lead_deflection_deg=11.0,
            active_wrist_torque_nm=10.0,
        )


def test_action_reaction_conventions_and_double_count_guard() -> None:
    """Keep shaft_on_hands = -hands_on_club explicit and reject double-counting."""
    bal = compute_grip_wrench_balance(
        shaft_rebound_on_hands_nm=-35.433,
        active_wrist_on_club_nm=10.0,
        includes_rebound_in_net_wrench=False,
    )
    assert bal.shaft_on_hands_couple_nm == pytest.approx(-35.433)
    assert bal.hands_on_shaft_reaction_nm == pytest.approx(35.433)
    assert bal.net_hand_couple_nm == pytest.approx(-25.433, rel=1e-6)

    with pytest.raises(ValueError, match="double-counting"):
        compute_grip_wrench_balance(
            shaft_rebound_on_hands_nm=-35.433,
            active_wrist_on_club_nm=10.0,
            includes_rebound_in_net_wrench=True,
        )


def test_table_7_10_recovers_total_accel_and_labels_force_norm() -> None:
    """Table 7.10 must include gravity/damping/elastic terms and distinguish force norm."""
    table = build_table_7_10_decomposition(STUDY6_THREE_LINK_SNAPSHOT)

    flex_sum = sum(table.flexible_contributions_rad_s2.values())
    rigid_sum = sum(table.rigid_contributions_rad_s2.values())
    assert flex_sum == pytest.approx(table.flexible_total_accel_rad_s2, abs=1e-9)
    assert rigid_sum == pytest.approx(table.rigid_total_accel_rad_s2, abs=1e-9)
    for key in (
        "control",
        "momentum",
        "gravity",
        "joint_damping",
        "shaft_elastic",
        "shaft_damping",
    ):
        assert key in table.flexible_contributions_rad_s2
        assert key in table.rigid_contributions_rad_s2

    assert table.rigid_contributions_rad_s2["shaft_elastic"] == pytest.approx(0.0)
    assert table.rigid_contributions_rad_s2["shaft_damping"] == pytest.approx(0.0)
    assert table.force_metric_label == "Shaft interface force norm ||F_interface|| (N)"
    assert "transverse" not in table.force_metric_label.lower()


def test_rendered_summary_removes_banned_overclaim_tokens() -> None:
    """Summary text must not contain unsupported guaranteeing/overpowers/universal claims."""
    bundle = separate_shaft_rebound_from_model(STUDY6_THREE_LINK_SNAPSHOT)
    md = render_study6_summary_markdown(bundle)
    lowered = md.lower()
    for token in BANNED_OVERCLAIM_TOKENS:
        assert token not in lowered
    assert "hypothetical" in lowered
    assert "euclidean norm" in lowered
