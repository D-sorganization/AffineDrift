"""Separate assumed shaft-rebound loads from 3-link model results (#5463).

Keeps the hypothetical 11 deg / 465 N / +10 N*m hand-rebound example distinct
from the stored 3-link flexible-shaft simulation output, enforces explicit
action-reaction sign conventions summed per body, and checks Table 7.10 term
closure against the totals stored by the Study 6 calculation.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Final

from src.alpha_war.study6_snapshot import (
    CLOSURE_TOLERANCE_RAD_S2,
    REQUIRED_ACCEL_TERMS,
    ThreeLinkStudy6Snapshot,
)

BANNED_OVERCLAIM_TOKENS: Final[tuple[str, ...]] = (
    "guaranteeing",
    "overpowers",
    "overwhelms",
    "universal negative",
)


@dataclass(frozen=True)
class ModelRolloutSummary:
    """Actual 3-link flexible-shaft simulation values at impact."""

    sample_time_s: float
    shaft_deflection_deg: float
    shaft_elastic_moment_nm: float
    shaft_damping_moment_nm: float
    shaft_interface_force_norm_n: float
    interface_quantity_kind: str


@dataclass(frozen=True)
class HypotheticalReboundExample:
    """Explicitly labeled hypothetical example with no population inference."""

    classification: str
    causal_or_population_inference: bool
    lead_deflection_deg: float
    grip_separation_m: float
    opposed_hand_force_n: float
    force_couple_from_rebound_nm: float
    active_wrist_torque_nm: float
    cross_body_scalar_sum_nm: float
    cross_body_sum_is_net_couple: bool
    input_provenance: str


@dataclass(frozen=True)
class SeparatedStudy6Bundle:
    """Separated Study 6 output: model rollout vs. hypothetical example."""

    model_rollout: ModelRolloutSummary
    hypothetical_rebound_example: HypotheticalReboundExample


@dataclass(frozen=True)
class CantileverReboundDerivation:
    """Euler-Bernoulli cantilever rebound estimate with explicit EI and uncertainty."""

    flexural_rigidity_nm2: float
    effective_length_m: float
    grip_separation_m: float
    lead_deflection_deg: float
    load_case: str
    deflection_angle_kind: str
    boundary_conditions: str
    bending_moment_nm: float
    opposed_hand_force_n: float
    opposed_hand_force_uncertainty_n: float
    couple_on_club_from_hands_nm: float
    source_note: str


@dataclass(frozen=True)
class GripWrenchBalance:
    """Action-reaction grip couple balance, summed per body without double-counting.

    Body each term acts on:
      * ``shaft_on_hands_couple_nm``: on the hands (passive shaft rebound).
      * ``hands_on_shaft_reaction_nm``: on the club (third-law reaction of the above).
      * ``active_wrist_on_club_nm``: on the club (muscle torque at the grip).
      * ``couple_on_club_from_hands_nm``: sum of the two club-body terms.
      * ``couple_on_hands_from_club_nm``: its third-law reaction on the hands.
    """

    shaft_on_hands_couple_nm: float
    hands_on_shaft_reaction_nm: float
    active_wrist_on_club_nm: float
    couple_on_club_from_hands_nm: float
    couple_on_hands_from_club_nm: float


@dataclass(frozen=True)
class Table710Decomposition:
    """Regenerated Table 7.10 with complete distal angular acceleration closure."""

    sample_time_s: float
    force_metric_label: str
    shaft_interface_force_norm_n: float
    flexible_contributions_rad_s2: dict[str, float]
    rigid_contributions_rad_s2: dict[str, float]
    flexible_total_accel_rad_s2: float
    rigid_total_accel_rad_s2: float
    flexible_closure_residual_rad_s2: float
    rigid_closure_residual_rad_s2: float


def _require_positive_finite(value: float, name: str) -> None:
    """Validate that a numeric parameter is strictly positive and finite."""
    if not math.isfinite(value) or value <= 0.0:
        raise ValueError(f"{name} must be positive and finite, got {value}")


def _require_finite(value: float, name: str) -> None:
    """Validate that a numeric parameter is finite."""
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite, got {value}")


def separate_shaft_rebound_from_model(
    snapshot: ThreeLinkStudy6Snapshot,
) -> SeparatedStudy6Bundle:
    """Return 3-link model rollout separate from the hypothetical 465 N example."""
    model_rollout = ModelRolloutSummary(
        sample_time_s=snapshot.sample_time_s,
        shaft_deflection_deg=snapshot.shaft_deflection_deg,
        shaft_elastic_moment_nm=snapshot.shaft_elastic_moment_nm,
        shaft_damping_moment_nm=snapshot.shaft_damping_moment_nm,
        shaft_interface_force_norm_n=snapshot.shaft_interface_force_norm_n,
        interface_quantity_kind="euclidean_force_norm",
    )
    inputs = snapshot.hypothetical_inputs
    rebound_nm = -inputs.grip_separation_m * inputs.opposed_hand_force_n
    hypothetical = HypotheticalReboundExample(
        classification="hypothetical_independent_example",
        causal_or_population_inference=False,
        lead_deflection_deg=inputs.lead_deflection_deg,
        grip_separation_m=inputs.grip_separation_m,
        opposed_hand_force_n=inputs.opposed_hand_force_n,
        force_couple_from_rebound_nm=rebound_nm,
        active_wrist_torque_nm=inputs.active_wrist_torque_nm,
        cross_body_scalar_sum_nm=inputs.stored_cross_body_scalar_sum_nm,
        cross_body_sum_is_net_couple=False,
        input_provenance=(
            "Assumed, uncited illustrative inputs stored in Study 6 "
            f"({snapshot.provenance['source_path']} @ {snapshot.provenance['source_commit']}); "
            "not from the 3-link rollout. The rebound couple acts on the hands and the "
            "active wrist torque on the club, so their scalar sum is not a net couple."
        ),
    )
    return SeparatedStudy6Bundle(
        model_rollout=model_rollout,
        hypothetical_rebound_example=hypothetical,
    )


def derive_cantilever_rebound_loads(
    *,
    flexural_rigidity_nm2: float,
    effective_length_m: float,
    grip_separation_m: float,
    lead_deflection_deg: float,
    active_wrist_torque_nm: float,
    ei_uncertainty_frac: float,
) -> CantileverReboundDerivation:
    """Estimate grip loads for a cantilever clamped at the grip with a tip point load.

    ``lead_deflection_deg`` is the tip slope relative to the clamped grip. For a tip
    point load P, Euler-Bernoulli gives theta_tip = P L^2 / (2 EI), so
    P = 2 EI theta / L^2 and the root (grip) moment is M = P L = 2 EI theta / L.
    The opposed hand forces carry M across ``grip_separation_m``. Because F is linear
    in EI, ``ei_uncertainty_frac`` (caller-supplied, e.g. from shaft EI-profile
    measurements) propagates as the same fraction of F.
    """
    _require_positive_finite(flexural_rigidity_nm2, "flexural_rigidity_nm2")
    _require_positive_finite(effective_length_m, "effective_length_m")
    _require_positive_finite(grip_separation_m, "grip_separation_m")
    _require_finite(lead_deflection_deg, "lead_deflection_deg")
    _require_finite(active_wrist_torque_nm, "active_wrist_torque_nm")
    if not math.isfinite(ei_uncertainty_frac) or ei_uncertainty_frac < 0.0:
        raise ValueError(f"ei_uncertainty_frac must be non-negative, got {ei_uncertainty_frac}")

    theta_rad = math.radians(lead_deflection_deg)
    tip_load_n = 2.0 * flexural_rigidity_nm2 * theta_rad / effective_length_m**2
    bending_moment_nm = tip_load_n * effective_length_m
    opposed_force_n = abs(bending_moment_nm) / grip_separation_m
    balance = compute_grip_wrench_balance(
        shaft_rebound_on_hands_nm=-bending_moment_nm,
        active_wrist_on_club_nm=active_wrist_torque_nm,
        includes_rebound_in_net_wrench=False,
    )
    return CantileverReboundDerivation(
        flexural_rigidity_nm2=flexural_rigidity_nm2,
        effective_length_m=effective_length_m,
        grip_separation_m=grip_separation_m,
        lead_deflection_deg=lead_deflection_deg,
        load_case="tip_point_load",
        deflection_angle_kind="tip_slope_relative_to_clamped_grip",
        boundary_conditions="clamped_proximal_grip_free_distal_tip_tip_point_load",
        bending_moment_nm=bending_moment_nm,
        opposed_hand_force_n=opposed_force_n,
        opposed_hand_force_uncertainty_n=ei_uncertainty_frac * opposed_force_n,
        couple_on_club_from_hands_nm=balance.couple_on_club_from_hands_nm,
        source_note=(
            "Parametric Euler-Bernoulli tip-point-load cantilever estimate (root moment); "
            "EI uncertainty fraction supplied by the caller."
        ),
    )


def compute_grip_wrench_balance(
    *,
    shaft_rebound_on_hands_nm: float,
    active_wrist_on_club_nm: float,
    includes_rebound_in_net_wrench: bool,
) -> GripWrenchBalance:
    """Sum grip couples per body (see ``GripWrenchBalance``), refusing double-counting."""
    _require_finite(shaft_rebound_on_hands_nm, "shaft_rebound_on_hands_nm")
    _require_finite(active_wrist_on_club_nm, "active_wrist_on_club_nm")
    if includes_rebound_in_net_wrench and shaft_rebound_on_hands_nm != 0.0:
        raise ValueError(
            "Refusing double-counting: shaft_rebound_on_hands_nm is already included in net wrench."
        )
    hands_on_shaft_nm = -shaft_rebound_on_hands_nm
    on_club_nm = hands_on_shaft_nm + active_wrist_on_club_nm
    return GripWrenchBalance(
        shaft_on_hands_couple_nm=shaft_rebound_on_hands_nm,
        hands_on_shaft_reaction_nm=hands_on_shaft_nm,
        active_wrist_on_club_nm=active_wrist_on_club_nm,
        couple_on_club_from_hands_nm=on_club_nm,
        couple_on_hands_from_club_nm=-on_club_nm,
    )


def build_table_7_10_decomposition(
    snapshot: ThreeLinkStudy6Snapshot,
) -> Table710Decomposition:
    """Build Table 7.10 and check term closure against the stored independent totals."""
    flex_residual = _closure_residual(
        snapshot.flexible_contributions_rad_s2, snapshot.flexible_total_rad_s2, "flexible"
    )
    rigid_residual = _closure_residual(
        snapshot.rigid_contributions_rad_s2, snapshot.rigid_total_rad_s2, "rigid"
    )
    return Table710Decomposition(
        sample_time_s=snapshot.sample_time_s,
        force_metric_label="Shaft interface force norm ||F_interface|| (N)",
        shaft_interface_force_norm_n=snapshot.shaft_interface_force_norm_n,
        flexible_contributions_rad_s2=dict(snapshot.flexible_contributions_rad_s2),
        rigid_contributions_rad_s2=dict(snapshot.rigid_contributions_rad_s2),
        flexible_total_accel_rad_s2=snapshot.flexible_total_rad_s2,
        rigid_total_accel_rad_s2=snapshot.rigid_total_rad_s2,
        flexible_closure_residual_rad_s2=flex_residual,
        rigid_closure_residual_rad_s2=rigid_residual,
    )


def _closure_residual(terms: dict[str, float], stored_total: float, label: str) -> float:
    """Return sum(terms) - stored_total, raising if closure fails."""
    missing = [key for key in REQUIRED_ACCEL_TERMS if key not in terms]
    if missing:
        raise ValueError(f"{label} contributions missing required terms: {missing}")
    residual = math.fsum(terms.values()) - stored_total
    if abs(residual) > CLOSURE_TOLERANCE_RAD_S2:
        raise ValueError(
            f"{label} closure failed: terms sum differs from stored total by {residual} rad/s^2"
        )
    return residual


def render_study6_summary_markdown(bundle: SeparatedStudy6Bundle) -> str:
    """Render a scoped, neutral Markdown summary distinguishing model vs. example."""
    mr = bundle.model_rollout
    ex = bundle.hypothetical_rebound_example
    return (
        f"3-link rollout at t = {mr.sample_time_s:.4f} s: "
        f"shaft deflection {mr.shaft_deflection_deg:.3f} deg, "
        f"elastic moment {mr.shaft_elastic_moment_nm:+.3f} N*m, "
        f"interface force Euclidean norm {mr.shaft_interface_force_norm_n:.3f} N.\n\n"
        f"Hypothetical independent example (no causal or population inference): "
        f"assumed {ex.lead_deflection_deg:.1f} deg deflection and "
        f"{ex.opposed_hand_force_n:.1f} N opposed hand force give a rebound couple of "
        f"{ex.force_couple_from_rebound_nm:+.3f} N*m on the hands, while the assumed "
        f"{ex.active_wrist_torque_nm:+.1f} N*m wrist torque acts on the club; the two act "
        "on different bodies, so their scalar sum is not a net couple."
    )
