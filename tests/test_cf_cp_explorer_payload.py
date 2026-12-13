"""Contracts for the CF/CP explorer payload built from a verified bundle (#5917, WP-6)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from scripts.verify_reproducibility_bundle import BUNDLE_SCHEMA_VERSION
from src.tools.build_cf_cp_explorer_payload import (
    EXPLORER_SCHEMA,
    ExplorerPayloadError,
    build_explorer_payload,
    write_explorer_payload,
)


def _bundle(
    root: Path,
    results: list[dict[str, object]],
    evidence: dict[str, float],
    *,
    corrupt: bool = False,
) -> Path:
    """Write a minimal valid bundle, optionally with a drifted artifact digest."""
    (root / "results").mkdir(parents=True)
    data = json.dumps(evidence, sort_keys=True).encode("utf-8")
    (root / "results/evidence.json").write_bytes(data)
    manifest = {
        "schema_version": BUNDLE_SCHEMA_VERSION,
        "bundle_id": "cf-cp-test",
        "protocol_id": "morad-release-regime",
        "source": {"repository": "D-sorganization/UpstreamDrift", "commit": "a" * 40},
        "environment_pins": {"python": "3.12"},
        "artifacts": [
            {
                "path": "results/evidence.json",
                "sha256": "0" * 64 if corrupt else hashlib.sha256(data).hexdigest(),
                "byte_size": len(data),
                "kind": "result",
            }
        ],
        "declared_results": [
            {
                "name": result["name"],
                "value": result["value"],
                "absolute_tolerance": result.get("absolute_tolerance", 0.0),
                "unit": result.get("unit", "deg"),
                "evidence_path": "results/evidence.json",
                "evidence_key": result["name"],
            }
            for result in results
        ],
    }
    (root / "bundle_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return root


def _paired_bundle(root: Path) -> Path:
    return _bundle(
        root,
        [
            {"name": "cp_release_angle", "value": 11.0},
            {"name": "margin", "value": 0.5, "unit": "m"},
            {"name": "cf_release_angle", "value": 12.5},
        ],
        {"cf_release_angle": 12.5, "cp_release_angle": 11.0, "margin": 0.5},
    )


def test_payload_reports_provenance_and_sorted_results(tmp_path: Path) -> None:
    payload = build_explorer_payload(_paired_bundle(tmp_path / "bundle"))

    assert payload["schema"] == EXPLORER_SCHEMA
    assert payload["bundle_id"] == "cf-cp-test"
    assert payload["protocol_id"] == "morad-release-regime"
    assert payload["source"] == {"repository": "D-sorganization/UpstreamDrift", "commit": "a" * 40}
    assert [result["name"] for result in payload["results"]] == [
        "cf_release_angle",
        "cp_release_angle",
        "margin",
    ]


def test_matching_prefixes_form_one_comparison_and_unpaired_stay_out(tmp_path: Path) -> None:
    comparison = build_explorer_payload(_paired_bundle(tmp_path / "bundle"))["comparisons"][0]

    assert comparison["metric"] == "release_angle"
    assert comparison["cf"]["name"] == "cf_release_angle"
    assert comparison["cp"]["name"] == "cp_release_angle"
    assert comparison["difference"] == 1.5
    assert comparison["relative_difference"] == pytest.approx(1.5 / 11.0)


def test_a_zero_cp_value_has_no_relative_difference(tmp_path: Path) -> None:
    bundle = _bundle(
        tmp_path / "bundle",
        [
            {"name": "cf_gap", "value": 1.0, "unit": "m"},
            {"name": "cp_gap", "value": 0.0, "unit": "m"},
        ],
        {"cf_gap": 1.0, "cp_gap": 0.0},
    )

    comparison = build_explorer_payload(bundle)["comparisons"][0]
    assert comparison["difference"] == 1.0
    assert comparison["relative_difference"] is None


def test_duplicate_result_names_are_rejected(tmp_path: Path) -> None:
    bundle = _bundle(
        tmp_path / "bundle",
        [{"name": "cf_gap", "value": 1.0, "unit": "m"}] * 2,
        {"cf_gap": 1.0},
    )

    with pytest.raises(ExplorerPayloadError, match="duplicate"):
        build_explorer_payload(bundle)


def test_drifted_bundle_fails_closed_without_writing(tmp_path: Path) -> None:
    bundle = _bundle(
        tmp_path / "bundle",
        [{"name": "cf_gap", "value": 1.0, "unit": "m"}],
        {"cf_gap": 1.0},
        corrupt=True,
    )
    output = tmp_path / "explorer.json"

    with pytest.raises(Exception, match="artifact mismatch"):
        write_explorer_payload(bundle, output)
    assert not output.exists()


def test_written_payload_is_byte_deterministic(tmp_path: Path) -> None:
    bundle = _paired_bundle(tmp_path / "bundle")
    first, second = tmp_path / "first.json", tmp_path / "second.json"

    write_explorer_payload(bundle, first)
    write_explorer_payload(bundle, second)

    assert first.read_bytes() == second.read_bytes()
