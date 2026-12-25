"""Contracts for the CF/CP explorer payload built from the approved bundle (#5917, WP-6).

The payload is the only data surface shared by the Quarto article and the
self-hosted explorer, so it must be unreachable except through the #5915
owner-pin gate: a bundle that merely passes the verifier is not authority.
"""

from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path
from typing import Any

import pytest

from scripts.build_cf_cp_explorer_payload import main as wrapper_main
from scripts.verify_reproducibility_bundle import (
    BUNDLE_SCHEMA_VERSION,
    BundleVerificationError,
    manifest_sha256,
)
from src.tools.build_cf_cp_explorer_payload import (
    EXPLORER_SCHEMA,
    ExplorerPayloadError,
    assert_explorer_payload,
    build_explorer_payload,
    main,
    write_explorer_payload,
)
from src.tools.morad_cf_cp_bundle import (
    PIN_SCHEMA_VERSION,
    BundleNotIngestedError,
    ProvenanceMismatchError,
    ingest_bundle,
)

pytestmark = [pytest.mark.unit, pytest.mark.headless_safe]

SOURCE_REPO = "D-sorganization/UpstreamDrift"
SOURCE_COMMIT = "a" * 40
BUNDLE_ID = "cf-cp-test"
PROTOCOL_ID = "morad-release-regime"
EVIDENCE_NAME = "results/evidence.json"


def _bundle(
    root: Path,
    results: list[dict[str, Any]],
    evidence: dict[str, float],
    *,
    corrupt: bool = False,
    bundle_id: str = BUNDLE_ID,
) -> Path:
    """Write a minimal verifier-clean bundle, optionally with a drifted artifact digest."""
    (root / "results").mkdir(parents=True)
    data = json.dumps(evidence, sort_keys=True).encode("utf-8")
    (root / EVIDENCE_NAME).write_bytes(data)
    manifest = {
        "schema_version": BUNDLE_SCHEMA_VERSION,
        "bundle_id": bundle_id,
        "protocol_id": PROTOCOL_ID,
        "source": {"repository": SOURCE_REPO, "commit": SOURCE_COMMIT},
        "environment_pins": {"python": "3.12"},
        "artifacts": [
            {
                "path": EVIDENCE_NAME,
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
                "evidence_path": EVIDENCE_NAME,
                "evidence_key": result["name"],
            }
            for result in results
        ],
    }
    (root / "bundle_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return root


def _pin(root: Path, name: str = "approved_bundle_pin.json", **over: Any) -> Path:
    """Write an owner approval pin, optionally mutated to model a different bundle."""
    manifest = root / "bundle" / "bundle_manifest.json"
    body: dict[str, Any] = {
        "schema_version": PIN_SCHEMA_VERSION,
        "bundle_id": BUNDLE_ID,
        "protocol_id": PROTOCOL_ID,
        "source_repository": SOURCE_REPO,
        "source_commit": SOURCE_COMMIT,
        "manifest_sha256": manifest_sha256(manifest.parent),
    }
    body.update(over)
    pin_path = root / name
    pin_path.write_text(json.dumps(body, indent=2, sort_keys=True), encoding="utf-8")
    return pin_path


PAIRED_RESULTS = [
    {"name": "cp_release_angle", "value": 11.0},
    {"name": "margin", "value": 0.5, "unit": "m"},
    {"name": "cf_release_angle", "value": 12.5},
]
PAIRED_EVIDENCE = {"cf_release_angle": 12.5, "cp_release_angle": 11.0, "margin": 0.5}


def _paired_bundle(root: Path) -> tuple[Path, Path]:
    """Return a pinned CF/CP bundle and its matching owner approval."""
    bundle = _bundle(root / "bundle", PAIRED_RESULTS, PAIRED_EVIDENCE)
    return bundle, _pin(root)


def test_payload_reports_provenance_and_sorted_results(tmp_path: Path) -> None:
    bundle, pin = _paired_bundle(tmp_path)

    payload = build_explorer_payload(bundle, pin_path=pin)

    assert payload["schema"] == EXPLORER_SCHEMA
    assert payload["bundle_id"] == BUNDLE_ID
    assert payload["protocol_id"] == PROTOCOL_ID
    assert payload["source"] == {"repository": SOURCE_REPO, "commit": SOURCE_COMMIT}
    names = [result["name"] for result in payload["results"]]
    assert names == ["cf_release_angle", "cp_release_angle", "margin"]


def test_payload_fields_are_exactly_the_pinned_declared_facts(tmp_path: Path) -> None:
    bundle, pin = _paired_bundle(tmp_path)
    facts = ingest_bundle(bundle, pin_path=pin)

    payload = build_explorer_payload(bundle, pin_path=pin)

    assert payload["results"] == [
        {
            "name": result.name,
            "value": result.value,
            "absolute_tolerance": result.absolute_tolerance,
            "unit": result.unit,
        }
        for result in sorted(facts.declared_results, key=lambda item: item.name)
    ]


def test_matching_prefixes_form_one_comparison_and_unpaired_stay_out(tmp_path: Path) -> None:
    bundle, pin = _paired_bundle(tmp_path)

    comparison = build_explorer_payload(bundle, pin_path=pin)["comparisons"][0]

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
    pin = _pin(tmp_path)

    comparison = build_explorer_payload(bundle, pin_path=pin)["comparisons"][0]

    assert (comparison["difference"], comparison["relative_difference"]) == (1.0, None)


def test_mismatched_units_in_a_pair_are_rejected(tmp_path: Path) -> None:
    bundle = _bundle(
        tmp_path / "bundle",
        [
            {"name": "cf_gap", "value": 1.0, "unit": "m"},
            {"name": "cp_gap", "value": 0.5, "unit": "deg"},
        ],
        {"cf_gap": 1.0, "cp_gap": 0.5},
    )
    pin = _pin(tmp_path)

    with pytest.raises(ExplorerPayloadError, match="different units"):
        build_explorer_payload(bundle, pin_path=pin)


def test_duplicate_result_names_are_rejected(tmp_path: Path) -> None:
    bundle = _bundle(
        tmp_path / "bundle",
        [{"name": "cf_gap", "value": 1.0, "unit": "m"}] * 2,
        {"cf_gap": 1.0},
    )
    pin = _pin(tmp_path)

    # Since #5915 the bundle verifier refuses the repeated name before the payload
    # layer sees it; the payload layer's own duplicate check is pinned by the
    # shared contract cases in tests/fixtures/cf-cp-explorer.contract.json.
    with pytest.raises(BundleVerificationError, match="repeated"):
        build_explorer_payload(bundle, pin_path=pin)


def test_verifier_clean_bundle_outside_the_pin_yields_no_payload(tmp_path: Path) -> None:
    bundle = _bundle(
        tmp_path / "bundle",
        PAIRED_RESULTS,
        PAIRED_EVIDENCE,
        bundle_id="unapproved-run",
    )
    pin = _pin(tmp_path)

    with pytest.raises(ProvenanceMismatchError):
        build_explorer_payload(bundle, pin_path=pin)


def test_unapproved_bundle_writes_no_payload_file(tmp_path: Path) -> None:
    bundle = _bundle(
        tmp_path / "bundle",
        PAIRED_RESULTS,
        PAIRED_EVIDENCE,
        bundle_id="unapproved-run",
    )
    output = tmp_path / "explorer.json"

    with pytest.raises(ProvenanceMismatchError):
        write_explorer_payload(bundle, output, pin_path=_pin(tmp_path))
    assert not output.exists()


def test_missing_owner_pin_keeps_the_payload_closed(tmp_path: Path) -> None:
    bundle, _ = _paired_bundle(tmp_path)

    with pytest.raises(BundleNotIngestedError):
        build_explorer_payload(bundle, pin_path=tmp_path / "absent_pin.json")


def test_drifted_bundle_fails_closed_without_writing(tmp_path: Path) -> None:
    bundle = _bundle(
        tmp_path / "bundle",
        [{"name": "cf_gap", "value": 1.0, "unit": "m"}],
        {"cf_gap": 1.0},
        corrupt=True,
    )
    output = tmp_path / "explorer.json"

    with pytest.raises(Exception, match="artifact mismatch"):
        write_explorer_payload(bundle, output, pin_path=_pin(tmp_path))
    assert not output.exists()


def test_projected_payload_satisfies_the_explorer_contract(tmp_path: Path) -> None:
    bundle, pin = _paired_bundle(tmp_path)

    assert_explorer_payload(build_explorer_payload(bundle, pin_path=pin))


def test_non_finite_evidence_never_reaches_a_written_payload(tmp_path: Path) -> None:
    bundle = _bundle(
        tmp_path / "bundle",
        [
            {"name": "cf_gap", "value": float("nan"), "unit": "m"},
            {"name": "cp_gap", "value": 0.5, "unit": "m"},
        ],
        {"cf_gap": float("nan"), "cp_gap": 0.5},
    )
    pin = _pin(tmp_path)
    output = tmp_path / "explorer.json"

    # Since #5915 the bundle verifier refuses the NaN token before the payload
    # layer sees it; the payload layer's own finite check is pinned by
    # tests/test_cf_cp_explorer_payload_contract.py.
    with pytest.raises(BundleVerificationError, match="non-finite"):
        write_explorer_payload(bundle, output, pin_path=pin)
    assert not output.exists()
    assert main(_cli_args(bundle, pin, output)) == 1
    assert not output.exists()


def test_written_payload_is_byte_deterministic(tmp_path: Path) -> None:
    bundle, pin = _paired_bundle(tmp_path)
    first, second = tmp_path / "first.json", tmp_path / "second.json"

    write_explorer_payload(bundle, first, pin_path=pin)
    write_explorer_payload(bundle, second, pin_path=pin)

    assert first.read_bytes() == second.read_bytes()


def _cli_args(bundle: Path, pin: Path, out: Path) -> list[str]:
    return ["--bundle-dir", str(bundle), "--pin-file", str(pin), "--out", str(out)]


def test_cli_writes_the_payload_the_explorer_embeds(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    bundle, pin = _paired_bundle(tmp_path)
    output = tmp_path / "static" / "cf-cp-explorer.json"
    caplog.set_level(logging.INFO)

    assert main(_cli_args(bundle, pin, output)) == 0

    written = json.loads(output.read_text(encoding="utf-8"))
    assert written == build_explorer_payload(bundle, pin_path=pin)
    assert written["schema"] == EXPLORER_SCHEMA
    assert "payload written" in caplog.text


def test_cli_refusal_and_absence_stay_distinct_and_write_nothing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    bundle, pin = _paired_bundle(tmp_path)
    wrong = _pin(tmp_path, name="wrong_pin.json", source_commit="c" * 40)
    refused = tmp_path / "refused.json"
    caplog.set_level(logging.INFO)

    assert main(_cli_args(bundle, wrong, refused)) == 1
    assert "ERROR:" in caplog.text
    assert not refused.exists()

    missing = tmp_path / "absent" / "no-such-bundle.json"
    assert main(_cli_args(tmp_path / "absent", pin, missing)) == 2
    assert "NOT INGESTED" in caplog.text
    assert not missing.exists()


def test_cli_wrapper_delegates_to_the_module_main() -> None:
    assert wrapper_main is main


@pytest.mark.parametrize("target", ["manifest", "pin"])
def test_cli_refuses_a_repeated_json_key_and_writes_nothing(tmp_path: Path, target: str) -> None:
    bundle, pin = _paired_bundle(tmp_path)
    source = pin if target == "pin" else bundle / "bundle_manifest.json"
    text = source.read_text(encoding="utf-8")
    assert '"bundle_id":' in text
    source.write_text(
        text.replace('"bundle_id":', '"bundle_id": "other", "bundle_id":', 1), encoding="utf-8"
    )
    out = tmp_path / "payload.json"
    assert main(_cli_args(bundle, pin, out)) == 1
    assert not out.exists()
