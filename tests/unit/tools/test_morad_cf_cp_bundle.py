"""MORAD CF/CP bundle ingestion gate (#5915, CF/CP epic step 3).

The gate must fail closed: no facts escape unless a bundle passes the #5916
verifier and matches the owner-approved pin file. No scientific number is
authored here; every value flows from the verified bundle bytes.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from scripts.verify_reproducibility_bundle import (
    BUNDLE_SCHEMA_VERSION,
    BundleVerificationError,
    verify_bundle_dir,
)
from src.tools.morad_cf_cp_bundle import (
    PIN_SCHEMA_VERSION,
    ApprovedBundlePin,
    BundleNotIngestedError,
    DeclaredResult,
    PinValidationError,
    ProvenanceMismatchError,
    ingest_bundle,
    load_pin,
    main,
)

pytestmark = [pytest.mark.unit, pytest.mark.headless_safe]

CSV = b"player,club,peak_force_n\npro,driver,12.5\n"
METRICS = json.dumps({"peak_force_n": 12.5}, indent=2).encode("utf-8")
PIN_COMMIT = "a" * 40
OLD_PIN_VERSION = "affinedrift.morad-bundle-pin/v1"
NO_BUNDLE_DIGEST = hashlib.sha256(b"no bundle staged").hexdigest()


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _art(path: str, data: bytes, kind: str) -> dict[str, Any]:
    return {"path": path, "sha256": _sha(data), "byte_size": len(data), "kind": kind}


def _manifest(**over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "schema_version": BUNDLE_SCHEMA_VERSION,
        "bundle_id": "morad-cf-cp-run-001",
        "protocol_id": "morad-cf-cp",
        "source": {"repository": "D-sorganization/UpstreamDrift", "commit": PIN_COMMIT},
        "environment_pins": {"python": "3.12.14"},
        "artifacts": [
            _art("data/inputs.csv", CSV, "data"),
            _art("results/metrics.json", METRICS, "result"),
        ],
        "declared_results": [
            {
                "name": "peak force",
                "value": 12.5,
                "absolute_tolerance": 1e-9,
                "unit": "N",
                "evidence_path": "results/metrics.json",
                "evidence_key": "peak_force_n",
            }
        ],
    }
    base.update(over)
    return base


def _bundle(tmp_path: Path, **over: Any) -> Path:
    root = tmp_path / "bundle"
    (root / "data").mkdir(parents=True)
    (root / "results").mkdir()
    (root / "data" / "inputs.csv").write_bytes(CSV)
    (root / "results" / "metrics.json").write_bytes(METRICS)
    (root / "bundle_manifest.json").write_text(
        json.dumps(_manifest(**over), indent=2), encoding="utf-8"
    )
    return root


def _pin(tmp_path: Path, name: str = "approved_bundle_pin.json", **over: Any) -> Path:
    """Write a pin; its digest is that of the bundle staged at ``tmp_path / "bundle"``."""
    manifest = tmp_path / "bundle" / "bundle_manifest.json"
    base: dict[str, Any] = {
        "schema_version": PIN_SCHEMA_VERSION,
        "bundle_id": "morad-cf-cp-run-001",
        "protocol_id": "morad-cf-cp",
        "source_repository": "D-sorganization/UpstreamDrift",
        "source_commit": PIN_COMMIT,
        "manifest_sha256": _sha(manifest.read_bytes()) if manifest.is_file() else NO_BUNDLE_DIGEST,
    }
    base.update(over)
    pin_path = tmp_path / name
    pin_path.write_text(json.dumps(base, indent=2), encoding="utf-8")
    return pin_path


def test_matching_approved_pin_returns_every_declared_result(tmp_path: Path) -> None:
    facts = ingest_bundle(_bundle(tmp_path), pin_path=_pin(tmp_path))
    assert (facts.bundle_id, facts.protocol_id, facts.source_repository) == (
        "morad-cf-cp-run-001",
        "morad-cf-cp",
        "D-sorganization/UpstreamDrift",
    )
    assert (facts.source_commit, facts.artifacts_verified) == (PIN_COMMIT, 2)
    assert facts.declared_results == (
        DeclaredResult("peak force", 12.5, "N", 1e-9, "results/metrics.json", "peak_force_n"),
    )


def test_missing_bundle_or_pin_is_reported_as_not_ingested(tmp_path: Path) -> None:
    with pytest.raises(BundleNotIngestedError):
        ingest_bundle(tmp_path / "absent", pin_path=_pin(tmp_path))
    with pytest.raises(BundleNotIngestedError):
        ingest_bundle(_bundle(tmp_path), pin_path=tmp_path / "no_pin.json")


def test_forged_or_digested_bundle_never_yields_facts_even_with_a_matching_pin(
    tmp_path: Path,
) -> None:
    bundle = _bundle(tmp_path)
    (bundle / "data" / "inputs.csv").write_bytes(CSV + b"tampered\n")
    with pytest.raises(BundleVerificationError):
        ingest_bundle(bundle, pin_path=_pin(tmp_path))


@pytest.mark.parametrize("literal", ["NaN", "Infinity"])
def test_non_finite_declared_result_never_becomes_a_fact(tmp_path: Path, literal: str) -> None:
    """#5915: a NaN value or an infinite tolerance compares equal to any evidence."""
    bundle = _bundle(tmp_path)
    manifest_path = bundle / "bundle_manifest.json"
    field = '"value": 12.5' if literal == "NaN" else '"absolute_tolerance": 1e-09'
    text = manifest_path.read_text(encoding="utf-8")
    assert text.count(field) == 1
    manifest_path.write_text(
        text.replace(field, f"{field.split(':')[0]}: {literal}"), encoding="utf-8"
    )
    with pytest.raises(BundleVerificationError, match="non-finite"):
        ingest_bundle(bundle, pin_path=_pin(tmp_path))


@pytest.mark.parametrize(
    "mutation",
    [
        pytest.param(lambda p: p.update(schema_version=OLD_PIN_VERSION), id="version"),
        pytest.param(lambda p: p.update(surprise=1), id="unknown-field"),
        pytest.param(lambda p: p.update(source_commit="deadbeef"), id="short-commit"),
        pytest.param(lambda p: p.update(protocol_id=""), id="empty-protocol"),
        pytest.param(lambda p: p.pop("bundle_id"), id="missing-field"),
        pytest.param(lambda p: p.pop("manifest_sha256"), id="missing-digest"),
        pytest.param(lambda p: p.update(manifest_sha256="A" * 64), id="uppercase-digest"),
        pytest.param(lambda p: p.update(manifest_sha256="a" * 63), id="short-digest"),
        pytest.param(lambda p: p.update(manifest_sha256="a" * 65), id="long-digest"),
        pytest.param(lambda p: p.update(manifest_sha256="g" * 64), id="non-hex-digest"),
        pytest.param(lambda p: p.update(manifest_sha256="a" * 64 + "\n"), id="newline-digest"),
        pytest.param(lambda p: p.update(manifest_sha256=int("1" * 64)), id="non-string-digest"),
        pytest.param(lambda p: p.update(manifest_sha256=""), id="empty-digest"),
    ],
)
def test_invalid_pin_fails_closed(
    tmp_path: Path, mutation: Callable[[dict[str, Any]], None]
) -> None:
    pin_path = _pin(tmp_path)
    pin_body = json.loads(pin_path.read_text(encoding="utf-8"))
    before = dict(pin_body)
    mutation(pin_body)
    changed = {k for k in before | pin_body if before.get(k) != pin_body.get(k)}
    pin_path.write_text(json.dumps(pin_body, indent=2), encoding="utf-8")
    with pytest.raises(
        PinValidationError, match={"source_commit": "commit SHA"}.get(field := changed.pop(), field)
    ):
        load_pin(pin_path)


@pytest.mark.parametrize(
    "manifest_over,pin_over",
    [
        pytest.param({"bundle_id": "other"}, {}, id="bundle-id"),
        pytest.param({"protocol_id": "other-protocol"}, {}, id="protocol-id"),
        pytest.param(
            {"source": {"repository": "someone/else", "commit": PIN_COMMIT}}, {}, id="repository"
        ),
        pytest.param({}, {"source_commit": "b" * 40}, id="commit"),
    ],
)
def test_bundle_diverging_from_the_approved_pin_is_refused(
    tmp_path: Path, manifest_over: dict[str, Any], pin_over: dict[str, Any]
) -> None:
    bundle = _bundle(tmp_path, **manifest_over)
    pin_path = _pin(tmp_path, **pin_over)
    with pytest.raises(ProvenanceMismatchError, match="approved") as caught:
        ingest_bundle(bundle, pin_path=pin_path)
    assert "manifest sha256" not in str(caught.value)


def _restage_changed_result(bundle: Path) -> None:
    """Change the declared value and its evidence together, keeping the bundle clean."""
    metrics = json.dumps({"peak_force_n": 13.0}, indent=2).encode("utf-8")
    (bundle / "results" / "metrics.json").write_bytes(metrics)
    manifest = _manifest()
    manifest["artifacts"][1] = _art("results/metrics.json", metrics, "result")
    manifest["declared_results"][0]["value"] = 13.0
    (bundle / "bundle_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def _reserialize_manifest(bundle: Path) -> None:
    """Rewrite the same parsed manifest with different whitespace."""
    manifest_path = bundle / "bundle_manifest.json"
    before = manifest_path.read_text(encoding="utf-8")
    manifest_path.write_text(json.dumps(json.loads(before)), encoding="utf-8")
    assert manifest_path.read_text(encoding="utf-8") != before


@pytest.mark.parametrize(
    "restage",
    [_restage_changed_result, _reserialize_manifest],
    ids=["changed-result", "whitespace-only"],
)
def test_manifest_bytes_other_than_the_pinned_digest_are_refused(
    tmp_path: Path, restage: Callable[[Path], None]
) -> None:
    """Same bundle_id, protocol, repository and commit; only the manifest bytes differ."""
    bundle = _bundle(tmp_path)
    pin_path = _pin(tmp_path)
    approved = load_pin(pin_path).manifest_sha256
    restage(bundle)
    staged = _sha((bundle / "bundle_manifest.json").read_bytes())
    assert verify_bundle_dir(bundle).bundle_id == "morad-cf-cp-run-001"
    with pytest.raises(ProvenanceMismatchError, match="manifest sha256") as caught:
        ingest_bundle(bundle, pin_path=pin_path)
    assert staged in str(caught.value) and approved in str(caught.value)
    assert main(["--bundle-dir", str(bundle), "--pin-file", str(pin_path)]) == 1


def test_digest_mismatch_is_reported_before_identity_mismatches(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path, bundle_id="other")
    pin_path = _pin(tmp_path, manifest_sha256=NO_BUNDLE_DIGEST)
    with pytest.raises(ProvenanceMismatchError, match="manifest sha256"):
        ingest_bundle(bundle, pin_path=pin_path)


def test_version_one_pin_is_refused(tmp_path: Path) -> None:
    """The old five-field pin approves no bytes, so there is no fallback for it."""
    pin_path = _pin(tmp_path, schema_version=OLD_PIN_VERSION)
    body = json.loads(pin_path.read_text(encoding="utf-8"))
    del body["manifest_sha256"]
    pin_path.write_text(json.dumps(body), encoding="utf-8")
    with pytest.raises(PinValidationError, match="schema_version must be .*pin/v2"):
        ingest_bundle(_bundle(tmp_path), pin_path=pin_path)


def test_load_pin_returns_the_typed_approval(tmp_path: Path) -> None:
    assert load_pin(_pin(tmp_path, bundle_id="b-2")) == ApprovedBundlePin(
        "b-2", "morad-cf-cp", "D-sorganization/UpstreamDrift", PIN_COMMIT, NO_BUNDLE_DIGEST
    )


def test_cli_wrapper_delegates_to_the_gate_main() -> None:
    from scripts.ingest_morad_cf_cp_bundle import main as wrapper_main

    assert wrapper_main is main


def test_cli_reports_facts_and_distinguishes_refusal_from_absence(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bundle = _bundle(tmp_path)
    pin_path = _pin(tmp_path)
    assert main(["--bundle-dir", str(bundle), "--pin-file", str(pin_path)]) == 0
    assert "ingested" in capsys.readouterr().out
    assert main(["--bundle-dir", str(bundle), "--pin-file", str(pin_path), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["source_commit"] == PIN_COMMIT
    assert payload["declared_results"][0]["evidence_key"] == "peak_force_n"
    wrong = _pin(tmp_path, name="wrong_pin.json", source_commit="c" * 40)
    assert main(["--bundle-dir", str(bundle), "--pin-file", str(wrong)]) == 1
    assert "ERROR:" in capsys.readouterr().err
    assert main(["--bundle-dir", str(tmp_path / "absent"), "--pin-file", str(pin_path)]) == 2
    assert "NOT INGESTED" in capsys.readouterr().err


def test_cli_streams_carry_one_clean_report_per_call(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """#6365: repeated runs must not duplicate or cross-connect stdout and stderr.

    The CLI reporting moved from bare print() to logging to satisfy no-print-in-src;
    this pins the observable contract that made the change behaviour-preserving: one
    JSON document per call on stdout, refusals only on stderr, nothing leaked.
    """
    bundle, pin_path = _bundle(tmp_path), _pin(tmp_path)
    argv = ["--bundle-dir", str(bundle), "--pin-file", str(pin_path), "--json"]
    for _ in range(2):
        assert main(argv) == 0
        captured = capsys.readouterr()
        assert json.loads(captured.out)["bundle_id"] == "morad-cf-cp-run-001"
        assert captured.err == ""
    assert main(["--bundle-dir", str(tmp_path / "absent"), "--pin-file", str(pin_path)]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("NOT INGESTED")


@pytest.mark.parametrize(
    ("new", "match"),
    [
        ('"bundle_id": "other", "bundle_id":', "approved_bundle_pin.json repeats .*'bundle_id'"),
        ('"x": [{"k": 1, "k": 2}], "bundle_id":', "approved_bundle_pin.json repeats .*'k'"),
        (f'"x": 1{"0" * 5000}, "bundle_id":', "not valid"),
        (f'"bundle_id": 1{"0" * 400}, "was":', "unknown fields"),
    ],
    ids=["repeat-top", "repeat-nested-in-list", "integer-past-digit-limit", "huge-integer"],
)
def test_ambiguous_or_undecodable_pin_is_refused(tmp_path: Path, new: str, match: str) -> None:
    pin_path = _pin(tmp_path)
    text = pin_path.read_text(encoding="utf-8")
    assert text.count('"bundle_id":') == 1
    pin_path.write_text(text.replace('"bundle_id":', new), encoding="utf-8")
    with pytest.raises(PinValidationError, match=match):
        load_pin(pin_path)
    assert main(["--bundle-dir", str(_bundle(tmp_path)), "--pin-file", str(pin_path)]) == 1


def test_repeated_manifest_key_never_becomes_a_fact(tmp_path: Path) -> None:
    bundle, pin_path = _bundle(tmp_path), _pin(tmp_path)
    manifest_path = bundle / "bundle_manifest.json"
    text = manifest_path.read_text(encoding="utf-8")
    manifest_path.write_text(text.replace('"unit":', '"unit": "kN", "unit":'), encoding="utf-8")
    with pytest.raises(BundleVerificationError, match="bundle_manifest.json repeats .*'unit'"):
        ingest_bundle(bundle, pin_path=pin_path)
    assert main(["--bundle-dir", str(bundle), "--pin-file", str(pin_path)]) == 1
