"""Failing-first TDD tests for Alpha War v1 WSCG provenance and pointwise ZTCF (#5462)."""

from __future__ import annotations

import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PROVENANCE_JSON = REPO_ROOT / "research/alpha-war/work/wscg_ztcf_provenance.json"
INTERPRETATION_MD = REPO_ROOT / "research/alpha-war/work/wscg_ztcf_interpretation.md"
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
    assert pw["base_couple_nm"] == -22.8148
    computed_pct = round(abs(pw["ztcf_couple_nm"]) / abs(pw["base_couple_nm"]) * 100.0, 2)
    assert computed_pct == 86.04
    assert pw["modeled_magnitude_ratio_pct"] == 86.04


def test_wscg_ztcf_interpretation_preserves_hold_and_provenance_wording() -> None:
    """Interpretation doc keeps do-not-publish hold and rejects empirical/causal claims."""
    text = INTERPRETATION_MD.read_text(encoding="utf-8")
    lower = text.lower()
    for required_header_flag in ("draft: true", "listing: false", "status: do-not-publish"):
        assert required_header_flag in text
    for required_phrase in (
        "project-originated planar",
        "86.04%",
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
