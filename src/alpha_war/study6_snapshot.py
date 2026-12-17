"""Load the stored Study 6 three-link snapshot with provenance (#5463).

The JSON beside this module is a verbatim copy of ``study_6_shaft_flex_contribution``
from ``research/alpha-war/calcs/alpha_war_calculations.json`` on the research branch
(PR #5327 head 7913da98); the file records the source path, commit and digests.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

REQUIRED_ACCEL_TERMS: Final[tuple[str, ...]] = (
    "control",
    "momentum",
    "gravity",
    "joint_damping",
    "shaft_elastic",
    "shaft_damping",
)


STUDY6_SNAPSHOT_PATH: Final[Path] = Path(__file__).with_name("study6_three_link_snapshot.json")
REQUIRED_PROVENANCE_KEYS: Final[tuple[str, ...]] = ("source_path", "source_commit", "source_key")
# Closure is exact up to float round-off: the stored totals were summed from the same terms.
CLOSURE_TOLERANCE_RAD_S2: Final[float] = 1e-9
# The stored hypothetical couples are rounded to 1e-3 N*m in the source JSON.
STORED_COUPLE_ROUNDING_NM: Final[float] = 1e-3
_STUDY_KEY: Final[str] = "upstream_drift_matched_3link_study"
_HYPOTHETICAL_KEY: Final[str] = "two_hand_beam_rebound_wrench_model"


@dataclass(frozen=True)
class HypotheticalReboundInputs:
    """Assumed, uncited inputs of the stored two-hand rebound example."""

    lead_deflection_deg: float
    grip_separation_m: float
    opposed_hand_force_n: float
    active_wrist_torque_nm: float
    stored_force_couple_nm: float
    stored_cross_body_scalar_sum_nm: float


@dataclass(frozen=True)
class ThreeLinkStudy6Snapshot:
    """Stored 3-link flexible-vs-rigid model rollout at impact, with provenance."""

    provenance: dict[str, str]
    sample_time_s: float
    shaft_deflection_deg: float
    shaft_elastic_moment_nm: float
    shaft_damping_moment_nm: float
    shaft_interface_force_norm_n: float
    flexible_contributions_rad_s2: dict[str, float]
    rigid_contributions_rad_s2: dict[str, float]
    flexible_total_rad_s2: float
    rigid_total_rad_s2: float
    rigid_wrist_angle_rad: float
    flexible_wrist_angle_rad: float
    hypothetical_inputs: HypotheticalReboundInputs


def _split_terms(raw: dict[str, Any], label: str) -> tuple[dict[str, float], float]:
    """Separate the stored per-term contributions from the stored independent total."""
    if "total" not in raw:
        raise ValueError(f"{label} has no stored total")
    terms = {key: float(value) for key, value in raw.items() if key != "total"}
    missing = [key for key in REQUIRED_ACCEL_TERMS if key not in terms]
    if missing:
        raise ValueError(f"{label} missing required terms: {missing}")
    return terms, float(raw["total"])


def _parse_hypothetical(raw: dict[str, Any]) -> HypotheticalReboundInputs:
    """Read the stored hypothetical example and check its couple arithmetic."""
    inputs = HypotheticalReboundInputs(
        lead_deflection_deg=float(raw["lead_deflection_deg"]),
        grip_separation_m=float(raw["grip_separation_m"]),
        opposed_hand_force_n=float(raw["opposed_hand_force_magnitude_n_assumed"]),
        active_wrist_torque_nm=float(raw["active_right_wrist_torque_nm_assumed"]),
        stored_force_couple_nm=float(raw["force_couple_from_assumed_opposed_forces_nm"]),
        stored_cross_body_scalar_sum_nm=float(raw["net_scalar_sum_of_assumed_nm"]),
    )
    couple = -inputs.grip_separation_m * inputs.opposed_hand_force_n
    if abs(couple - inputs.stored_force_couple_nm) > STORED_COUPLE_ROUNDING_NM:
        raise ValueError(f"stored force couple {inputs.stored_force_couple_nm} != {couple}")
    return inputs


def load_study6_snapshot(path: Path = STUDY6_SNAPSHOT_PATH) -> ThreeLinkStudy6Snapshot:
    """Load the Study 6 snapshot copied verbatim from the research-branch calculations.

    Preconditions: the file records ``source_path``, ``source_commit`` and
    ``source_key`` and each contribution block carries its stored ``total``.
    """
    raw = json.loads(path.read_text(encoding="utf-8"))
    provenance = raw.get("provenance", {})
    for key in REQUIRED_PROVENANCE_KEYS:
        if not provenance.get(key):
            raise ValueError(f"snapshot provenance missing {key}")
    study6 = raw[provenance["source_key"]]
    study = study6[_STUDY_KEY]
    flexible, flexible_total = _split_terms(
        study["distal_angular_accel_contributions_flexible_rad_s2"], "flexible"
    )
    rigid, rigid_total = _split_terms(
        study["distal_angular_accel_contributions_rigid_rad_s2"], "rigid"
    )
    return ThreeLinkStudy6Snapshot(
        provenance={key: str(value) for key, value in provenance.items()},
        sample_time_s=float(study["sample_time_s"]),
        shaft_deflection_deg=float(study["shaft_deflection_deg"]),
        shaft_elastic_moment_nm=float(study["shaft_elastic_moment_nm"]),
        shaft_damping_moment_nm=float(study["shaft_damping_moment_nm"]),
        shaft_interface_force_norm_n=float(study["shaft_interface_force_norm_n"]),
        flexible_contributions_rad_s2=flexible,
        rigid_contributions_rad_s2=rigid,
        flexible_total_rad_s2=flexible_total,
        rigid_total_rad_s2=rigid_total,
        rigid_wrist_angle_rad=float(study["rigid_wrist_angle_at_same_time_rad"]),
        flexible_wrist_angle_rad=float(study["flexible_wrist_angle_at_same_time_rad"]),
        hypothetical_inputs=_parse_hypothetical(study6[_HYPOTHETICAL_KEY]),
    )


STUDY6_THREE_LINK_SNAPSHOT: Final[ThreeLinkStudy6Snapshot] = load_study6_snapshot()
