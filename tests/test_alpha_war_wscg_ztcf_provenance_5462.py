"""Contracts for Alpha War v1 WSCG provenance and pointwise ZTCF interpretation (#5462)."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROVENANCE_JSON = ROOT / "research/alpha-war/work/wscg_ztcf_provenance.json"
INTERPRETATION_MD = ROOT / "research/alpha-war/work/wscg_ztcf_interpretation.md"
_HEX40_RE = re.compile(r"^[0-9a-f]{40}$")
_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")


def test_wscg_provenance_json_integrity_and_ratio() -> None:
    data = json.loads(PROVENANCE_JSON.read_text(encoding="utf-8"))
    assert _HEX40_RE.match(data["upstream_commit"])
    assert _HEX40_RE.match(data["wscg_audit_commit"])
    assert data["model_tier"] == "project_originated_planar_simulation"
    assert data["independent_replication"] is False
    assert data["physiological_muscle_share"] is False
    assert data["ztcf_zeroing_scope"] == "all_applied_joint_torques_disabled"

    hashes = data["wscg_input_sha256"]
    assert len(hashes) == 3
    for path, digest in hashes.items():
        assert path.startswith(
            "docs/research/proximal_distal_energy_transfer/data/wscg_two_hand_raw/"
        )
        assert _HEX64_RE.match(digest)

    snap = data["pointwise_ztcf_snapshot"]
    assert "_midhand_alpha_couple_nm" in snap["couple_definition"]
    computed_pct = round(
        abs(snap["ztcf_passive_couple_mid_nm"]) / abs(snap["total_hand_couple_mid_nm"]) * 100.0,
        2,
    )
    assert snap["modeled_magnitude_ratio_pct"] == computed_pct


def test_wscg_interpretation_markdown_matches_provenance_and_audit() -> None:
    prov = json.loads(PROVENANCE_JSON.read_text(encoding="utf-8"))
    snap = prov["pointwise_ztcf_snapshot"]
    text = INTERPRETATION_MD.read_text(encoding="utf-8")
    lower = text.lower()

    for flag in ("draft: true", "listing: false", "status: do-not-publish"):
        assert flag in text

    for required in (
        "project-originated planar",
        "all applied joint torques are disabled",
        "_midhand_alpha_couple_nm",
        f"{snap['modeled_magnitude_ratio_pct']:.2f}%",
        "same-state modeled signed-component",
        str(snap["time_s"]),
        "clm-mch-04",
        "qualified (model-scenario diagnostic)",
        prov["wscg_audit_commit"],
    ):
        assert required in lower, f"missing required phrase: {required}"

    for forbidden in (
        "high-resolution empirical dataset",
        "unavoidable physical cause",
        "unavoidable mathematical consequence",
        "measured share of physiological muscle torque",
        "active wrist actuator commands are zeroed",
    ):
        assert forbidden not in lower, f"forbidden wording present: {forbidden}"
