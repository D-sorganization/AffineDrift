#!/usr/bin/env python3
"""Read-only gate binding the CF/CP explorer payload to the claim-gated bundle (#5915).

The claim gate (``verify_claim_evidence_gate``) proves that published claims are bound
to a verified, upstream-pinned bundle. The explorer payload (#5917) is projected from
that bundle's declared results. This verifier closes the seam between them: it first
requires the owner approval pin to name the bundle (``ingest_bundle``), then runs the
claim gate, then refuses any payload whose provenance, declared numbers, or strings
disagree with the gated bundle. It never writes to disk, and every contract is an
explicit guard, so it behaves identically under ``python -O``.

Exit status: 0 when the payload mounts on the gated bundle, 1 on a pin mismatch or a
gate, provenance, drift, or hygiene failure, 2 on an absent bundle or pin, a malformed
pin or payload, or unreadable input.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, cast

from scripts import verify_reproducibility_bundle as bundle_verifier
from scripts.cf_cp import verify_claim_evidence_gate as claim_gate
from src.tools.build_cf_cp_explorer_payload import ExplorerPayloadError, assert_explorer_payload
from src.tools.morad_cf_cp_bundle import (
    DEFAULT_PIN_PATH,
    BundleNotIngestedError,
    MoradIngestError,
    PinValidationError,
    ingest_bundle,
)

SETTINGS_PATH = Path(__file__).resolve().parents[2] / "config" / "cf_cp_explorer_mount.json"
RESULT_ATOL = claim_gate.DEFAULT_ATOL


class ExplorerMountError(ValueError):
    """Base class for every fail-closed explorer mount outcome."""


class ExplorerMountContractError(ExplorerMountError):
    """The bundle or owner pin is absent, or the pin or payload is malformed (exit 2)."""


def load_result_rtol(path: Path = SETTINGS_PATH) -> float:
    """Read ``result_rtol`` from the settings file: a finite float in ``[0, 1)``.

    Explicit guards, so a bad setting fails closed under ``python -O`` too.
    """
    text = path.read_text(encoding="utf-8")
    document = bundle_verifier.parse_strict_json(text, str(path), ExplorerMountContractError)
    if not isinstance(document, dict):
        raise ExplorerMountContractError(f"{path} must hold a JSON object with result_rtol")
    value = document.get("result_rtol")
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ExplorerMountContractError(f"result_rtol must be a number, got {value!r}")
    if not 0.0 <= value < 1.0:
        raise ExplorerMountContractError(f"result_rtol must be finite and in [0, 1), got {value!r}")
    return float(value)


RESULT_RTOL = load_result_rtol()


class ExplorerMountGateError(ExplorerMountError):
    """The owner pin or claim-evidence gate refused the bundle, so nothing may mount."""


class ExplorerMountProvenanceError(ExplorerMountError):
    """The payload names a different bundle, repository, or upstream commit."""


class ExplorerMountDriftError(ExplorerMountError):
    """A payload result differs from the gated bundle's declared result."""


class ExplorerMountHygieneError(ExplorerMountError):
    """A payload string leaks a panel id or a deprecated unary zvcf token."""


@dataclass(frozen=True)
class ExplorerBundleMountReport:
    """Outcome of a passing mount check; ``handoff_sha256`` binds gate pins and payload."""

    ok: bool
    bundle_id: str
    upstream_commit: str
    bundle_manifest_sha256: str
    handoff_sha256: str
    checked_claims: int
    checked_results: int
    max_result_drift: float


def _canonical_bytes(document: Any) -> bytes:
    text = json.dumps(document, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return text.encode("utf-8")


def _load_payload(path: Path) -> dict[str, Any]:
    """Decode strict UTF-8 JSON and apply the #5917 explorer payload contract."""
    try:
        text = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as error:
        raise ExplorerMountContractError(f"{path} is not strict UTF-8 JSON: {error}") from error
    payload = bundle_verifier.parse_strict_json(text, str(path), ExplorerMountContractError)
    try:
        assert_explorer_payload(payload)
    except ExplorerPayloadError as error:
        raise ExplorerMountContractError(f"explorer payload contract: {error}") from error
    return cast("dict[str, Any]", payload)


def _string_leaves(node: Any) -> Iterator[str]:
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for key, value in node.items():
            yield key
            yield from _string_leaves(value)
    elif isinstance(node, list):
        for item in node:
            yield from _string_leaves(item)


def _verify_hygiene(payload: dict[str, Any]) -> None:
    for text in _string_leaves(payload):
        if any(pattern.search(text) for pattern in claim_gate.LEAK_PATTERNS):
            raise ExplorerMountHygieneError(f"payload string {text!r} leaks an internal token")


def _verify_provenance(
    payload: dict[str, Any], manifest: dict[str, Any], report: claim_gate.ClaimEvidenceGateReport
) -> None:
    source = payload["source"]
    expected = {
        "bundle_id": (payload["bundle_id"], manifest["bundle_id"]),
        "protocol_id": (payload["protocol_id"], manifest["protocol_id"]),
        "source.repository": (source["repository"], claim_gate.UPSTREAM_REPOSITORY),
        "source.commit": (source["commit"], report.upstream_commit),
    }
    for field, (found, wanted) in expected.items():
        if found != wanted:
            raise ExplorerMountProvenanceError(f"{field} is {found!r}, gated bundle has {wanted!r}")


def _number_drift(found: float, wanted: float, label: str) -> float:
    drift = abs(found - wanted)
    limit = max(RESULT_ATOL, RESULT_RTOL * max(abs(found), abs(wanted)))
    if not (math.isfinite(drift) and drift <= limit):  # NaN/Inf must fail closed
        raise ExplorerMountDriftError(f"{label} drifts by {drift!r} from the gated bundle")
    return drift


def _verify_results(payload: dict[str, Any], manifest: dict[str, Any]) -> float:
    """Require a one-to-one match between payload results and declared bundle results."""
    declared = {entry["name"]: entry for entry in manifest["declared_results"]}
    if len(declared) != len(manifest["declared_results"]):
        raise ExplorerMountDriftError("bundle declares duplicate result names")
    shown = {entry["name"]: entry for entry in payload["results"]}
    if shown.keys() != declared.keys():
        difference = sorted(shown.keys() ^ declared.keys())
        raise ExplorerMountDriftError(f"payload and bundle result names differ: {difference}")
    drift = 0.0
    for name, entry in shown.items():
        wanted = declared[name]
        if entry["unit"] != wanted["unit"]:
            raise ExplorerMountDriftError(f"{name!r} unit {entry['unit']!r} != {wanted['unit']!r}")
        for field in ("value", "absolute_tolerance"):
            found = _number_drift(float(entry[field]), float(wanted[field]), f"{name}.{field}")
            drift = max(drift, found)
    return drift


def _require_owner_approval(bundle_dir: Path, pin_path: Path) -> None:
    """Refuse any bundle the owner pin does not name; an absent pin is a refusal."""
    if not isinstance(pin_path, Path):
        raise ExplorerMountContractError(
            f"owner pin path must be a Path, got {type(pin_path).__name__}"
        )
    try:
        ingest_bundle(bundle_dir, pin_path=pin_path)
    except (BundleNotIngestedError, PinValidationError) as error:
        raise ExplorerMountContractError(f"owner pin gate: {error}") from error
    except (MoradIngestError, bundle_verifier.BundleVerificationError) as error:
        raise ExplorerMountGateError(f"owner pin gate refused the bundle: {error}") from error


def _run_claim_gate(bundle_dir: Path, claims_path: Path) -> claim_gate.ClaimEvidenceGateReport:
    try:
        return claim_gate.verify_claim_evidence_gate(bundle_dir, claims_path)
    except claim_gate.ClaimEvidenceGateError as error:
        raise ExplorerMountGateError(f"claim-evidence gate failed: {error}") from error


def verify_explorer_bundle_mount(
    bundle_dir: Path,
    claims_path: Path,
    explorer_payload_path: Path,
    *,
    pin_path: Path = DEFAULT_PIN_PATH,
) -> ExplorerBundleMountReport:
    """Verify that the explorer payload mounts on the approved, claim-gated bundle.

    Pre: the owner pin at ``pin_path`` names the bundle, then the claim gate passes on
    ``bundle_dir``/``claims_path`` (checked in that order, so the claims are never read
    for an unapproved bundle, nor the payload for a refused one). Post: returns a frozen report whose
    ``handoff_sha256`` is a canonical digest of the gate pins and the payload; raises a
    typed ``ExplorerMountError`` otherwise. Performs no filesystem writes.
    """
    _require_owner_approval(bundle_dir, pin_path)
    report = _run_claim_gate(bundle_dir, claims_path)
    manifest = bundle_verifier.load_manifest(bundle_dir)
    payload = _load_payload(explorer_payload_path)
    _verify_hygiene(payload)
    _verify_provenance(payload, manifest, report)
    drift = _verify_results(payload, manifest)
    handoff = hashlib.sha256(_canonical_bytes({"gate": asdict(report), "payload": payload}))
    return ExplorerBundleMountReport(
        ok=True,
        bundle_id=manifest["bundle_id"],
        upstream_commit=report.upstream_commit,
        bundle_manifest_sha256=report.bundle_manifest_sha256,
        handoff_sha256=handoff.hexdigest(),
        checked_claims=report.checked_claims,
        checked_results=len(payload["results"]),
        max_result_drift=drift,
    )


def main(argv: list[str] | None = None) -> int:
    """CLI: print a JSON report; exit 0 pass, 1 mount failure, 2 contract error."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-dir", type=Path, required=True)
    parser.add_argument("--claims", type=Path, required=True)
    parser.add_argument("--explorer-payload", type=Path, required=True)
    parser.add_argument("--pin-file", type=Path, default=DEFAULT_PIN_PATH)
    args = parser.parse_args(argv)
    try:
        report = verify_explorer_bundle_mount(
            args.bundle_dir, args.claims, args.explorer_payload, pin_path=args.pin_file
        )
    except (ExplorerMountContractError, OSError) as error:
        print(f"CONTRACT ERROR: {error}", file=sys.stderr)
        return 2
    except ExplorerMountError as error:
        print(f"MOUNT FAILURE: {error}", file=sys.stderr)
        return 1
    print(json.dumps(asdict(report), sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
