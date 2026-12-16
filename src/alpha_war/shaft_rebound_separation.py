"""Separate assumed shaft-rebound loads from 3-link model results (#5463).

Keeps the hypothetical 11 deg / 465 N / +10 N*m hand-rebound example distinct
from the stored 3-link flexible-shaft simulation output, enforces explicit
action-reaction sign conventions, and recovers full Table 7.10 acceleration
closure without double-counting or overclaim wording.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Final

BANNED_OVERCLAIM_TOKENS: Final[tuple[str, ...]] = (
    "guaranteeing",
    "overpowers",
    "overwhelms",
    "universal negative",
)

REQUIRED_ACCEL_TERMS: Final[tuple[str, ...]] = (
    "control",
    "momentum",
    "gravity",
    "joint_damping",
    "shaft_elastic",
    "shaft_damping",
)


@dataclass(frozen=True)
class ThreeLinkStudy6Snapshot:
    """Stored 3-link flexible-vs-rigid model rollout at impact."""

    sample_time_s: float
    shaft_deflection_deg: float
    shaft_elastic_moment_nm: float
    shaft_damping_moment_nm: float
    shaft_interface_force_norm_n: float
    flexible_contributions_rad_s2: dict[str, float]
    rigid_contributions_rad_s2: dict[str, float]
    rigid_wrist_angle_rad: float
    flexible_wrist_angle_rad: float


STUDY6_THREE_LINK_SNAPSHOT: Final[ThreeLinkStudy6Snapshot] = ThreeLinkStudy6Snapshot(
    sample_time_s=0.4275,
    shaft_deflection_deg=-3.5791729236945047,
    shaft_elastic_moment_nm=4.99746816133607,
    shaft_damping_moment_nm=-0.08326019457155077,
    shaft_interface_force_norm_n=56.37089718637489,
    flexible_contributions_rad_s2={
        "control": -401.55333623814386,
        "momentum": 57.051518440885346,
        "gravity": 1.8621578063940483,
        "joint_damping": 47.55412330839647,
        "shaft_elastic": 325.27624237371344,
        "shaft_damping": -5.4192567826780875,
    },
    rigid_contributions_rad_s2={
        "control": -401.55333623814386,
        "momentum": 57.051518440885346,
        "gravity": 1.8621578063940483,
        "joint_damping": 47.55412330839647,
        "shaft_elastic": 0.0,
        "shaft_damping": 0.0,
    },
    rigid_wrist_angle_rad=0.3561863964205145,
    flexible_wrist_angle_rad=0.37680466214687425,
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
    net_equivalent_grip_couple_nm: float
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
    boundary_conditions: str
    bending_moment_nm: float
    opposed_hand_force_n: float
    opposed_hand_force_uncertainty_n: float
    net_equivalent_grip_couple_nm: float
    source_note: str


@dataclass(frozen=True)
class GripWrenchBalance:
    """Action-reaction grip couple balance without double-counting."""

    shaft_on_hands_couple_nm: float
    hands_on_shaft_reaction_nm: float
    active_wrist_on_club_nm: float
    net_hand_couple_nm: float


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
    grip_sep_m = 0.0762
    opposed_n = 465.0
    rebound_nm = -grip_sep_m * opposed_n
    active_nm = 10.0
    hypothetical = HypotheticalReboundExample(
        classification="hypothetical_independent_example",
        causal_or_population_inference=False,
        lead_deflection_deg=11.0,
        grip_separation_m=grip_sep_m,
        opposed_hand_force_n=opposed_n,
        force_couple_from_rebound_nm=rebound_nm,
        active_wrist_torque_nm=active_nm,
        net_equivalent_grip_couple_nm=rebound_nm + active_nm,
        input_provenance=(
            "Assumed illustrative inputs (no EI or beam derivation); not from 3-link rollout."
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
    ei_uncertainty_frac: float = 0.10,
) -> CantileverReboundDerivation:
    """Compute cantilever bending moment and opposed hand force with explicit EI."""
    _require_positive_finite(flexural_rigidity_nm2, "flexural_rigidity_nm2")
    _require_positive_finite(effective_length_m, "effective_length_m")
    _require_positive_finite(grip_separation_m, "grip_separation_m")
    _require_finite(lead_deflection_deg, "lead_deflection_deg")
    _require_finite(active_wrist_torque_nm, "active_wrist_torque_nm")
    if not math.isfinite(ei_uncertainty_frac) or ei_uncertainty_frac < 0.0:
        raise ValueError(f"ei_uncertainty_frac must be non-negative, got {ei_uncertainty_frac}")

    theta_rad = math.radians(lead_deflection_deg)
    # Uniform-moment cantilever tip-slope: theta = M * L / (2 * EI) -> M = 2 * EI * theta / L.
    bending_moment_nm = 2.0 * flexural_rigidity_nm2 * theta_rad / effective_length_m
    opposed_force_n = abs(bending_moment_nm) / grip_separation_m
    uncertainty_n = ei_uncertainty_frac * opposed_force_n
    net_couple_nm = -math.copysign(bending_moment_nm, theta_rad) + active_wrist_torque_nm

    return CantileverReboundDerivation(
        flexural_rigidity_nm2=flexural_rigidity_nm2,
        effective_length_m=effective_length_m,
        grip_separation_m=grip_separation_m,
        lead_deflection_deg=lead_deflection_deg,
        boundary_conditions="clamped_proximal_grip_free_distal_tip",
        bending_moment_nm=bending_moment_nm,
        opposed_hand_force_n=opposed_force_n,
        opposed_hand_force_uncertainty_n=uncertainty_n,
        net_equivalent_grip_couple_nm=net_couple_nm,
        source_note=(
            "Parametric Euler-Bernoulli cantilever estimate with propagated EI uncertainty."
        ),
    )


def compute_grip_wrench_balance(
    *,
    shaft_rebound_on_hands_nm: float,
    active_wrist_on_club_nm: float,
    includes_rebound_in_net_wrench: bool,
) -> GripWrenchBalance:
    """Evaluate action-reaction grip balance while preventing double-counting."""
    _require_finite(shaft_rebound_on_hands_nm, "shaft_rebound_on_hands_nm")
    _require_finite(active_wrist_on_club_nm, "active_wrist_on_club_nm")
    if includes_rebound_in_net_wrench and shaft_rebound_on_hands_nm != 0.0:
        raise ValueError(
            "Refusing double-counting: shaft_rebound_on_hands_nm is already included in net wrench."
        )
    return GripWrenchBalance(
        shaft_on_hands_couple_nm=shaft_rebound_on_hands_nm,
        hands_on_shaft_reaction_nm=-shaft_rebound_on_hands_nm,
        active_wrist_on_club_nm=active_wrist_on_club_nm,
        net_hand_couple_nm=shaft_rebound_on_hands_nm + active_wrist_on_club_nm,
    )


def build_table_7_10_decomposition(
    snapshot: ThreeLinkStudy6Snapshot,
) -> Table710Decomposition:
    """Build Table 7.10 with all rigid/flexible terms recovering total acceleration."""
    for label, terms in (
        ("flexible_contributions_rad_s2", snapshot.flexible_contributions_rad_s2),
        ("rigid_contributions_rad_s2", snapshot.rigid_contributions_rad_s2),
    ):
        missing = [k for k in REQUIRED_ACCEL_TERMS if k not in terms]
        if missing:
            raise ValueError(f"{label} missing required terms: {missing}")

    flex_total = sum(snapshot.flexible_contributions_rad_s2.values())
    rigid_total = sum(snapshot.rigid_contributions_rad_s2.values())
    return Table710Decomposition(
        sample_time_s=snapshot.sample_time_s,
        force_metric_label="Shaft interface force norm ||F_interface|| (N)",
        shaft_interface_force_norm_n=snapshot.shaft_interface_force_norm_n,
        flexible_contributions_rad_s2=dict(snapshot.flexible_contributions_rad_s2),
        rigid_contributions_rad_s2=dict(snapshot.rigid_contributions_rad_s2),
        flexible_total_accel_rad_s2=flex_total,
        rigid_total_accel_rad_s2=rigid_total,
    )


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
        f"{ex.opposed_hand_force_n:.1f} N opposed hand force yield "
        f"{ex.net_equivalent_grip_couple_nm:+.3f} N*m for those stated inputs only."
    )
