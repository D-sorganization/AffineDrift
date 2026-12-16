"""Separate assumed shaft-rebound loads from 3-link model results (#5463).

Keeps the hypothetical 11 deg / 465 N / +10 N*m hand-rebound example distinct
from the stored 3-link flexible-shaft simulation output, enforces same-body
action-reaction sign conventions, and verifies Table 7.10 acceleration closure
against independent stored totals.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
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

CANTILEVER_LOAD_CASES: Final[dict[str, tuple[float, str]]] = {
    "cantilever_tip_point_load": (2.0, "tip_slope_theta_rad (M_root = 2*EI*theta/L)"),
    "cantilever_uniform_moment": (1.0, "tip_slope_theta_rad (M = EI*theta/L)"),
    "cantilever_tip_chord_deflection": (3.0, "tip_chord_angle_phi_rad (M_root = 3*EI*phi/L)"),
}


@dataclass(frozen=True)
class ThreeLinkStudy6Snapshot:
    source_path: str
    source_commit: str
    sample_time_s: float
    shaft_deflection_deg: float
    shaft_elastic_moment_nm: float
    shaft_damping_moment_nm: float
    shaft_interface_force_norm_n: float
    flexible_contributions_rad_s2: dict[str, float]
    rigid_contributions_rad_s2: dict[str, float]
    flexible_total_accel_rad_s2: float
    rigid_total_accel_rad_s2: float
    rigid_wrist_angle_rad: float
    flexible_wrist_angle_rad: float


def load_study6_snapshot_from_json(
    json_path: Path, *, source_commit: str
) -> ThreeLinkStudy6Snapshot:
    """Load Study 6 3-link snapshot from an ``alpha_war_calculations.json`` artifact."""
    if not source_commit.strip():
        raise ValueError("source_commit must be non-empty")
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    s6 = payload["study_6_shaft_flex_contribution"]["upstream_drift_matched_3link_study"]
    flex_raw = dict(s6["distal_angular_accel_contributions_flexible_rad_s2"])
    rigid_raw = dict(s6["distal_angular_accel_contributions_rigid_rad_s2"])
    flex_total, rigid_total = float(flex_raw.pop("total")), float(rigid_raw.pop("total"))
    return ThreeLinkStudy6Snapshot(
        str(json_path),
        source_commit.strip(),
        float(s6["sample_time_s"]),
        float(s6["shaft_deflection_deg"]),
        float(s6["shaft_elastic_moment_nm"]),
        float(s6["shaft_damping_moment_nm"]),
        float(s6["shaft_interface_force_norm_n"]),
        flex_raw,
        rigid_raw,
        flex_total,
        rigid_total,
        float(s6["rigid_wrist_angle_at_same_time_rad"]),
        float(s6["flexible_wrist_angle_at_same_time_rad"]),
    )


# Exact values from research/alpha-war/calcs/alpha_war_calculations.json @ 7913da98 (PR #5327).
STUDY6_THREE_LINK_SNAPSHOT: Final[ThreeLinkStudy6Snapshot] = ThreeLinkStudy6Snapshot(
    source_path="research/alpha-war/calcs/alpha_war_calculations.json",
    source_commit="7913da98",
    sample_time_s=0.4275,
    shaft_deflection_deg=-3.5791729236945047,
    shaft_elastic_moment_nm=4.99746816133607,
    shaft_damping_moment_nm=-0.08326019457155094,
    shaft_interface_force_norm_n=56.3708971863749,
    flexible_contributions_rad_s2={
        "control": -401.5533362381442,
        "momentum": 57.05151844088546,
        "gravity": 1.8621578063940536,
        "joint_damping": 47.55412330839652,
        "shaft_elastic": 325.2762423737137,
        "shaft_damping": -5.419256782678103,
    },
    rigid_contributions_rad_s2={
        "control": 58.83827519951244,
        "momentum": -22.82582051696625,
        "gravity": -3.2076713145038975,
        "joint_damping": -7.792137040568801,
        "shaft_elastic": 0.0,
        "shaft_damping": 0.0,
    },
    flexible_total_accel_rad_s2=24.771448908567404,
    rigid_total_accel_rad_s2=25.01264632747349,
    rigid_wrist_angle_rad=0.3561863964205145,
    flexible_wrist_angle_rad=0.3768046621468738,
)


@dataclass(frozen=True)
class ModelRolloutSummary:
    """Actual 3-link flexible-shaft simulation values at impact."""

    source_path: str
    source_commit: str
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
    """Euler-Bernoulli cantilever rebound estimate with explicit EI and load case."""

    flexural_rigidity_nm2: float
    effective_length_m: float
    grip_separation_m: float
    lead_deflection_deg: float
    load_case: str
    deflection_definition: str
    boundary_conditions: str
    bending_moment_nm: float
    opposed_hand_force_n: float
    opposed_hand_force_uncertainty_n: float
    ei_uncertainty_source: str
    source_note: str


@dataclass(frozen=True)
class GripWrenchBalance:
    """Same-body action-reaction grip couple balance without double-counting."""

    shaft_on_hands_couple_nm: float
    hands_on_shaft_reaction_nm: float
    active_wrist_on_club_nm: float
    club_on_hands_active_reaction_nm: float
    net_on_club_couple_nm: float
    net_on_hands_couple_nm: float
    body_frame_note: str


@dataclass(frozen=True)
class Table710Decomposition:
    """Regenerated Table 7.10 with independent distal angular acceleration closure."""

    source_path: str
    source_commit: str
    sample_time_s: float
    force_metric_label: str
    shaft_interface_force_norm_n: float
    flexible_contributions_rad_s2: dict[str, float]
    rigid_contributions_rad_s2: dict[str, float]
    flexible_total_accel_rad_s2: float
    rigid_total_accel_rad_s2: float


def _require_positive_finite(value: float, name: str) -> None:
    if not math.isfinite(value) or value <= 0.0:
        raise ValueError(f"{name} must be positive and finite, got {value}")


def _require_finite(value: float, name: str) -> None:
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite, got {value}")


def separate_shaft_rebound_from_model(
    snapshot: ThreeLinkStudy6Snapshot,
) -> SeparatedStudy6Bundle:
    """Return 3-link model rollout separate from the hypothetical 465 N example."""
    model_rollout = ModelRolloutSummary(
        source_path=snapshot.source_path,
        source_commit=snapshot.source_commit,
        sample_time_s=snapshot.sample_time_s,
        shaft_deflection_deg=snapshot.shaft_deflection_deg,
        shaft_elastic_moment_nm=snapshot.shaft_elastic_moment_nm,
        shaft_damping_moment_nm=snapshot.shaft_damping_moment_nm,
        shaft_interface_force_norm_n=snapshot.shaft_interface_force_norm_n,
        interface_quantity_kind="euclidean_force_norm",
    )
    grip_sep_m, opposed_n, active_nm = 0.0762, 465.0, 10.0
    rebound_nm = -grip_sep_m * opposed_n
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
        model_rollout=model_rollout, hypothetical_rebound_example=hypothetical
    )


def derive_cantilever_rebound_loads(
    *,
    flexural_rigidity_nm2: float,
    effective_length_m: float,
    grip_separation_m: float,
    lead_deflection_deg: float,
    load_case: str = "cantilever_tip_point_load",
    ei_uncertainty_frac: float = 0.10,
    ei_uncertainty_source: str = "parametric_sensitivity_assumption",
) -> CantileverReboundDerivation:
    """Compute cantilever bending moment and opposed hand force with explicit load case."""
    _require_positive_finite(flexural_rigidity_nm2, "flexural_rigidity_nm2")
    _require_positive_finite(effective_length_m, "effective_length_m")
    _require_positive_finite(grip_separation_m, "grip_separation_m")
    _require_finite(lead_deflection_deg, "lead_deflection_deg")
    if load_case not in CANTILEVER_LOAD_CASES:
        raise ValueError(f"Unsupported load_case: {load_case}")
    if not math.isfinite(ei_uncertainty_frac) or ei_uncertainty_frac < 0.0:
        raise ValueError(f"ei_uncertainty_frac must be non-negative, got {ei_uncertainty_frac}")
    if not ei_uncertainty_source.strip():
        raise ValueError("ei_uncertainty_source must be non-empty")

    coeff, deflection_def = CANTILEVER_LOAD_CASES[load_case]
    theta_rad = math.radians(lead_deflection_deg)
    bending_moment_nm = coeff * flexural_rigidity_nm2 * theta_rad / effective_length_m
    opposed_force_n = abs(bending_moment_nm) / grip_separation_m
    uncertainty_n = ei_uncertainty_frac * opposed_force_n

    return CantileverReboundDerivation(
        flexural_rigidity_nm2=flexural_rigidity_nm2,
        effective_length_m=effective_length_m,
        grip_separation_m=grip_separation_m,
        lead_deflection_deg=lead_deflection_deg,
        load_case=load_case,
        deflection_definition=deflection_def,
        boundary_conditions=f"clamped_proximal_grip_free_distal_tip; load_case={load_case}",
        bending_moment_nm=bending_moment_nm,
        opposed_hand_force_n=opposed_force_n,
        opposed_hand_force_uncertainty_n=uncertainty_n,
        ei_uncertainty_source=ei_uncertainty_source.strip(),
        source_note=(
            "Euler-Bernoulli cantilever estimate; e.g. EI=45 N*m^2, L=1.05 m, 11 deg tip slope "
            "gives ~16.46 N*m and ~216 N (not the uncited 465 N illustrative assumption)."
        ),
    )


def compute_grip_wrench_balance(
    *,
    shaft_rebound_on_hands_nm: float,
    active_wrist_on_club_nm: float,
    includes_rebound_in_net_wrench: bool,
) -> GripWrenchBalance:
    """Evaluate same-body action-reaction grip balance without double-counting."""
    _require_finite(shaft_rebound_on_hands_nm, "shaft_rebound_on_hands_nm")
    _require_finite(active_wrist_on_club_nm, "active_wrist_on_club_nm")
    if includes_rebound_in_net_wrench and shaft_rebound_on_hands_nm != 0.0:
        raise ValueError(
            "Refusing double-counting: shaft_rebound_on_hands_nm is already included in net wrench."
        )
    hands_on_shaft = -shaft_rebound_on_hands_nm
    club_on_hands_active = -active_wrist_on_club_nm
    return GripWrenchBalance(
        shaft_on_hands_couple_nm=shaft_rebound_on_hands_nm,
        hands_on_shaft_reaction_nm=hands_on_shaft,
        active_wrist_on_club_nm=active_wrist_on_club_nm,
        club_on_hands_active_reaction_nm=club_on_hands_active,
        net_on_club_couple_nm=hands_on_shaft + active_wrist_on_club_nm,
        net_on_hands_couple_nm=shaft_rebound_on_hands_nm + club_on_hands_active,
        body_frame_note=(
            "Same-body sums only: net_on_club sums torques on club; "
            "net_on_hands sums torques on hands."
        ),
    )


def build_table_7_10_decomposition(
    snapshot: ThreeLinkStudy6Snapshot,
) -> Table710Decomposition:
    """Build Table 7.10 and verify closure against independent stored totals."""
    for label, terms, expected_total in (
        (
            "flexible_contributions_rad_s2",
            snapshot.flexible_contributions_rad_s2,
            snapshot.flexible_total_accel_rad_s2,
        ),
        (
            "rigid_contributions_rad_s2",
            snapshot.rigid_contributions_rad_s2,
            snapshot.rigid_total_accel_rad_s2,
        ),
    ):
        missing = [k for k in REQUIRED_ACCEL_TERMS if k not in terms]
        if missing:
            raise ValueError(f"{label} missing required terms: {missing}")
        actual_sum = sum(terms.values())
        if abs(actual_sum - expected_total) > 1e-6:
            raise ValueError(
                f"{label} sum {actual_sum:.6f} mismatches stored total {expected_total:.6f}"
            )

    return Table710Decomposition(
        source_path=snapshot.source_path,
        source_commit=snapshot.source_commit,
        sample_time_s=snapshot.sample_time_s,
        force_metric_label="Shaft interface force norm ||F_interface|| (N)",
        shaft_interface_force_norm_n=snapshot.shaft_interface_force_norm_n,
        flexible_contributions_rad_s2=dict(snapshot.flexible_contributions_rad_s2),
        rigid_contributions_rad_s2=dict(snapshot.rigid_contributions_rad_s2),
        flexible_total_accel_rad_s2=snapshot.flexible_total_accel_rad_s2,
        rigid_total_accel_rad_s2=snapshot.rigid_total_accel_rad_s2,
    )


def render_study6_summary_markdown(bundle: SeparatedStudy6Bundle) -> str:
    """Render a scoped, neutral Markdown summary distinguishing model vs. example."""
    mr = bundle.model_rollout
    ex = bundle.hypothetical_rebound_example
    return (
        f"3-link rollout ({mr.source_path} @ {mr.source_commit}) at t = {mr.sample_time_s:.4f} s: "
        f"shaft deflection {mr.shaft_deflection_deg:.3f} deg, "
        f"elastic moment {mr.shaft_elastic_moment_nm:+.3f} N*m, "
        f"interface force Euclidean norm {mr.shaft_interface_force_norm_n:.3f} N.\n\n"
        f"Hypothetical independent example (no causal or population inference): "
        f"assumed {ex.lead_deflection_deg:.1f} deg deflection and "
        f"{ex.opposed_hand_force_n:.1f} N opposed hand force yield "
        f"{ex.net_equivalent_grip_couple_nm:+.3f} N*m for those stated inputs only."
    )
