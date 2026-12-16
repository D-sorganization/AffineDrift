"""Failing-first TDD tests for Alpha War v1 WSCG provenance and pointwise ZTCF (#5462)."""

from __future__ import annotations

import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PROVENANCE_JSON = REPO_ROOT / "research/alpha-war/work/wscg_ztcf_provenance.json"
INTERPRETATION_MD = REPO_ROOT / "research/alpha-war/work/wscg_ztcf_interpretation.md"
PINNED_LINKS_CONTRACT = REPO_ROOT / "data/companion/upstream_pinned_links.json"
COUPLE_COLUMN = "equivalent_midpoint_couple_local_source_z_nm"
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")


def test_wscg_ztcf_provenance_json_pins_hashes_and_pointwise_ratio() -> None:
    """Provenance JSON pins WSCG SHA-256 digests and computes 86.04% at t=0.2151s."""
    payload = json.loads(PROVENANCE_JSON.read_text(encoding="utf-8"))
    assert payload["upstream_commit"] == "b700e58941205af6f673f13ebbffcd30f8cca9d8"
    assert payload["wscg_audit_commit"] == "938df10ac8c2bd6c0aef119e4450dd48c5322a33"
    assert payload["model_tier"] == "project_originated_planar_simulation"
    assert payload["independent_replication"] is False
    assert payload["physiological_muscle_share"] is False

    hashes = payload["wscg_input_sha256"]
    assert set(hashes) == {
        "docs/research/proximal_distal_energy_transfer/data/wscg_two_hand_raw/base.csv",
        "docs/research/proximal_distal_energy_transfer/data/wscg_two_hand_raw/ztcf.csv",
        "docs/research/proximal_distal_energy_transfer/data/wscg_two_hand_raw/delta.csv",
    }
    for digest in hashes.values():
        assert HEX64_RE.match(digest)

    pw = payload["pointwise_ztcf_snapshot"]
    assert pw["time_s"] == 0.2151
    assert pw["ztcf_couple_nm"] == -19.6294
    assert pw["base_couple_nm"] == -22.7860
    assert pw["modeled_magnitude_ratio_pct"] == 86.15


def test_pointwise_snapshot_uses_one_column_definition_for_both_values() -> None:
    """Both couples come from the same raw CSV column; the ratio is derived, not asserted."""
    pw = json.loads(PROVENANCE_JSON.read_text(encoding="utf-8"))["pointwise_ztcf_snapshot"]
    hashed_inputs = json.loads(PROVENANCE_JSON.read_text(encoding="utf-8"))["wscg_input_sha256"]
    assert pw["couple_column"] == COUPLE_COLUMN
    for key in ("ztcf_source_file", "base_source_file"):
        assert pw[key] in hashed_inputs, f"{key} must be one of the SHA-pinned inputs"
    assert pw["ztcf_source_file"].endswith("/ztcf.csv")
    assert pw["base_source_file"].endswith("/base.csv")
    assert "recomputed" not in json.dumps(pw).lower()
    derived_pct = round(abs(pw["ztcf_couple_nm"]) / abs(pw["base_couple_nm"]) * 100.0, 2)
    assert pw["modeled_magnitude_ratio_pct"] == derived_pct


def test_interpretation_numbers_and_column_match_provenance_json() -> None:
    """Every number and the column name in the prose agree with the machine-readable JSON."""
    pw = json.loads(PROVENANCE_JSON.read_text(encoding="utf-8"))["pointwise_ztcf_snapshot"]
    text = INTERPRETATION_MD.read_text(encoding="utf-8")
    assert pw["couple_column"] in text
    for value in (pw["ztcf_couple_nm"], pw["base_couple_nm"]):
        assert f"{value:.4f}" in text
    percentages = set(re.findall(r"(\d+\.\d{2})%", text))
    assert percentages == {f"{pw['modeled_magnitude_ratio_pct']:.2f}"}


def test_ztcf_description_matches_pinned_audit_all_joint_torques() -> None:
    """The pinned audit disables all applied joint torques, not only the wrist actuators."""
    lower = INTERPRETATION_MD.read_text(encoding="utf-8").lower()
    assert "all applied joint torques" in lower
    payload = json.loads(PROVENANCE_JSON.read_text(encoding="utf-8"))
    assert payload["ztcf_zeroing_scope"] == "all_applied_joint_torques_disabled"
    assert "wrist actuator" not in lower
    assert "wrist commands" not in lower


def test_provenance_cites_private_upstream_without_fetchable_url() -> None:
    """Private UpstreamDrift audit is cited by commit and path so no link gate fetches it."""
    payload = json.loads(PROVENANCE_JSON.read_text(encoding="utf-8"))
    assert "wscg_audit_url" not in payload
    assert payload["wscg_audit_path"].endswith("WSCG_2024_LEGACY_EVIDENCE_AUDIT.md")
    for path in (PROVENANCE_JSON, INTERPRETATION_MD):
        assert "https://github.com/D-sorganization/UpstreamDrift" not in path.read_text(
            encoding="utf-8"
        )
    links_contract = json.loads(PINNED_LINKS_CONTRACT.read_text(encoding="utf-8"))
    assert "research" not in links_contract["scan_roots"]


def test_wscg_ztcf_interpretation_preserves_hold_and_provenance_wording() -> None:
    """Interpretation doc keeps do-not-publish hold and rejects empirical/causal claims."""
    text = INTERPRETATION_MD.read_text(encoding="utf-8")
    lower = text.lower()
    for required_header_flag in ("draft: true", "listing: false", "status: do-not-publish"):
        assert required_header_flag in text
    for required_phrase in (
        "project-originated planar",
        "86.15%",
        "same-state modeled signed-component",
        "0.2151",
        "clm-mch-04",
        "qualified (model-scenario diagnostic)",
        "938df10ac8c2bd6c0aef119e4450dd48c5322a33",
    ):
        assert required_phrase in lower
    for forbidden_phrase in (
        "high-resolution empirical dataset",
        "unavoidable physical cause",
        "unavoidable mathematical consequence",
        "measured share of physiological muscle torque",
    ):
        assert forbidden_phrase not in lower
