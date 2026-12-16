"""Tests for separating assumed shaft-rebound loads from model results (#5463)."""

from __future__ import annotations

import json
import math
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from src.alpha_war.shaft_rebound_separation import (
    BANNED_OVERCLAIM_TOKENS,
    build_table_7_10_decomposition,
    compute_grip_wrench_balance,
    derive_cantilever_rebound_loads,
    render_study6_summary_markdown,
    separate_shaft_rebound_from_model,
)
from src.alpha_war.study6_snapshot import (
    STUDY6_SNAPSHOT_PATH,
    STUDY6_THREE_LINK_SNAPSHOT,
    load_study6_snapshot,
)

# Independent totals stored by the Study 6 calculation on the research branch
# (PR #5327 head 7913da98, research/alpha-war/calcs/alpha_war_calculations.json).
STORED_FLEXIBLE_TOTAL_RAD_S2 = 24.771448908567404
STORED_RIGID_TOTAL_RAD_S2 = 25.01264632747349


def _rewrite_snapshot(tmp_path: Path, mutate: Callable[[dict[str, Any]], None]) -> Path:
    raw = json.loads(STUDY6_SNAPSHOT_PATH.read_text(encoding="utf-8"))
    mutate(raw)
    path = tmp_path / "snapshot.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    return path


def test_snapshot_records_source_path_and_commit() -> None:
    """The snapshot must name the stored research JSON and the commit it was copied from."""
    prov = STUDY6_THREE_LINK_SNAPSHOT.provenance
    assert prov["source_path"] == "research/alpha-war/calcs/alpha_war_calculations.json"
    assert prov["source_commit"] == "7913da9857dd422a62b0bf4194003bea829c50af"
    assert prov["source_key"] == "study_6_shaft_flex_contribution"


def test_snapshot_rigid_terms_are_the_stored_rigid_run_not_a_flexible_copy() -> None:
    """Rigid contributions come from the stored rigid rollout, not the flexible one."""
    rigid = STUDY6_THREE_LINK_SNAPSHOT.rigid_contributions_rad_s2
    flexible = STUDY6_THREE_LINK_SNAPSHOT.flexible_contributions_rad_s2
    assert rigid["control"] == pytest.approx(58.83827519951244, rel=1e-12)
    assert rigid["momentum"] == pytest.approx(-22.82582051696625, rel=1e-12)
    assert rigid["gravity"] == pytest.approx(-3.2076713145038975, rel=1e-12)
    assert rigid["joint_damping"] == pytest.approx(-7.792137040568801, rel=1e-12)
    assert rigid["control"] != pytest.approx(flexible["control"])
    assert "total" not in rigid and "total" not in flexible


def test_table_7_10_closes_against_stored_independent_totals() -> None:
    """Term sums must match the totals stored by the calculation, not a self-computed sum."""
    table = build_table_7_10_decomposition(STUDY6_THREE_LINK_SNAPSHOT)

    assert table.flexible_total_accel_rad_s2 == pytest.approx(STORED_FLEXIBLE_TOTAL_RAD_S2)
    assert table.rigid_total_accel_rad_s2 == pytest.approx(STORED_RIGID_TOTAL_RAD_S2)
    assert sum(table.flexible_contributions_rad_s2.values()) == pytest.approx(
        STORED_FLEXIBLE_TOTAL_RAD_S2, abs=1e-9
    )
    assert sum(table.rigid_contributions_rad_s2.values()) == pytest.approx(
        STORED_RIGID_TOTAL_RAD_S2, abs=1e-9
    )
    assert table.flexible_total_accel_rad_s2 - table.rigid_total_accel_rad_s2 == pytest.approx(
        -0.2412, abs=1e-4
    )
    assert table.rigid_contributions_rad_s2["shaft_elastic"] == 0.0
    assert table.rigid_contributions_rad_s2["shaft_damping"] == 0.0
    assert table.force_metric_label == "Shaft interface force norm ||F_interface|| (N)"


def test_table_7_10_rejects_terms_that_do_not_close(tmp_path: Path) -> None:
    """A tampered term must break closure against the stored total."""

    def bump_control(raw: dict[str, Any]) -> None:
        study = raw["study_6_shaft_flex_contribution"]["upstream_drift_matched_3link_study"]
        study["distal_angular_accel_contributions_rigid_rad_s2"]["control"] += 1.0

    snapshot = load_study6_snapshot(_rewrite_snapshot(tmp_path, bump_control))
    with pytest.raises(ValueError, match="closure"):
        build_table_7_10_decomposition(snapshot)


def test_loader_rejects_missing_provenance(tmp_path: Path) -> None:
    """A snapshot without a source commit is not admissible evidence."""

    def drop_commit(raw: dict[str, Any]) -> None:
        del raw["provenance"]["source_commit"]

    with pytest.raises(ValueError, match="source_commit"):
        load_study6_snapshot(_rewrite_snapshot(tmp_path, drop_commit))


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
    assert example.force_couple_from_rebound_nm == pytest.approx(-35.433)
    assert example.cross_body_scalar_sum_nm == pytest.approx(-25.433)
    assert example.cross_body_sum_is_net_couple is False


def test_cantilever_tip_point_load_case_and_formula() -> None:
    """Tip point load: theta_tip = P L^2 / (2 EI), root moment M = P L = 2 EI theta / L."""
    derived = derive_cantilever_rebound_loads(
        flexural_rigidity_nm2=45.0,
        effective_length_m=1.05,
        grip_separation_m=0.0762,
        lead_deflection_deg=11.0,
        active_wrist_torque_nm=10.0,
        ei_uncertainty_frac=0.10,
    )
    theta = math.radians(11.0)
    tip_load_n = 2.0 * 45.0 * theta / 1.05**2
    root_moment = tip_load_n * 1.05

    assert derived.load_case == "tip_point_load"
    assert derived.deflection_angle_kind == "tip_slope_relative_to_clamped_grip"
    assert "tip_point_load" in derived.boundary_conditions
    assert derived.bending_moment_nm == pytest.approx(root_moment, rel=1e-12)
    assert derived.bending_moment_nm == pytest.approx(16.456, abs=1e-3)
    assert derived.opposed_hand_force_n == pytest.approx(root_moment / 0.0762, rel=1e-12)
    assert derived.opposed_hand_force_n == pytest.approx(216.0, abs=0.5)
    assert derived.opposed_hand_force_uncertainty_n == pytest.approx(
        0.10 * derived.opposed_hand_force_n, rel=1e-12
    )
    assert derived.couple_on_club_from_hands_nm == pytest.approx(root_moment + 10.0)


def test_cantilever_requires_explicit_uncertainty_and_positive_ei() -> None:
    """EI uncertainty is caller-supplied (no unsourced default) and EI must be positive."""
    kwargs = dict(
        effective_length_m=1.05,
        grip_separation_m=0.0762,
        lead_deflection_deg=11.0,
        active_wrist_torque_nm=10.0,
    )
    with pytest.raises(TypeError):
        derive_cantilever_rebound_loads(flexural_rigidity_nm2=45.0, **kwargs)
    with pytest.raises(ValueError, match="flexural_rigidity_nm2"):
        derive_cantilever_rebound_loads(
            flexural_rigidity_nm2=0.0, ei_uncertainty_frac=0.1, **kwargs
        )


def test_grip_balance_sums_only_same_body_couples() -> None:
    """Couples are summed per body; third law relates the hands and club totals."""
    bal = compute_grip_wrench_balance(
        shaft_rebound_on_hands_nm=-35.433,
        active_wrist_on_club_nm=10.0,
        includes_rebound_in_net_wrench=False,
    )
    assert bal.shaft_on_hands_couple_nm == pytest.approx(-35.433)
    assert bal.hands_on_shaft_reaction_nm == pytest.approx(35.433)
    assert bal.couple_on_club_from_hands_nm == pytest.approx(45.433)
    assert bal.couple_on_hands_from_club_nm == pytest.approx(-45.433)
    assert not hasattr(bal, "net_hand_couple_nm")

    with pytest.raises(ValueError, match="double-counting"):
        compute_grip_wrench_balance(
            shaft_rebound_on_hands_nm=-35.433,
            active_wrist_on_club_nm=10.0,
            includes_rebound_in_net_wrench=True,
        )


def test_rendered_summary_removes_banned_overclaim_tokens() -> None:
    """Summary text must not contain unsupported guaranteeing/overpowers/universal claims."""
    bundle = separate_shaft_rebound_from_model(STUDY6_THREE_LINK_SNAPSHOT)
    md = render_study6_summary_markdown(bundle)
    lowered = md.lower()
    for token in BANNED_OVERCLAIM_TOKENS:
        assert token not in lowered
    assert "hypothetical" in lowered
    assert "euclidean norm" in lowered
    assert "different bodies" in lowered
