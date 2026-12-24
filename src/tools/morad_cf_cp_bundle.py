"""Ingest the pinned MORAD CF vs. CP reproducibility bundle (#5915, epic step 3).

The Dec-4 current-state review on #5915 fixes the order: UpstreamDrift produces
the evidence, and AffineDrift ingests exactly one bundle that passes the #5916
verifier at a pinned UpstreamDrift commit. This module is that gate. It invents
no scientific value: every number it returns was checksum-verified inside the
bundle and is additionally refused unless the bundle matches a small
owner-approved pin file (JSON with exactly ``PIN_FIELDS``; defaults
``DEFAULT_BUNDLE_ROOT`` / ``DEFAULT_PIN_PATH``). Until both are staged, it fails
closed.

The CLI lives in ``scripts/ingest_morad_cf_cp_bundle.py``.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from scripts.pinned_https import require_commit_sha
from scripts.verify_reproducibility_bundle import (
    BundleVerificationError,
    load_manifest,
    parse_strict_json,
    verify_bundle_dir,
)

PIN_SCHEMA_VERSION = "affinedrift.morad-bundle-pin/v1"
PIN_FIELDS = ("schema_version", "bundle_id", "protocol_id", "source_repository", "source_commit")
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BUNDLE_ROOT = REPO_ROOT / "data" / "morad_cf_cp" / "bundle"
DEFAULT_PIN_PATH = REPO_ROOT / "data" / "morad_cf_cp" / "approved_bundle_pin.json"


class MoradIngestError(RuntimeError):
    """Base for every refusal raised by the CF/CP ingestion gate."""


class BundleNotIngestedError(MoradIngestError):
    """Nothing has been ingested yet: the bundle directory or the pin is absent."""


class PinValidationError(MoradIngestError):
    """The owner pin file exists but is not a well-formed approval."""


class ProvenanceMismatchError(MoradIngestError):
    """A verifier-clean bundle was refused because it is not the pinned bundle."""


@dataclass(frozen=True)
class ApprovedBundlePin:
    """The owner-approved identity of the single ingestible CF/CP bundle."""

    bundle_id: str
    protocol_id: str
    source_repository: str
    source_commit: str


@dataclass(frozen=True)
class DeclaredResult:
    """One verifier-checked declared result, bound to its in-bundle evidence."""

    name: str
    value: float
    unit: str
    absolute_tolerance: float
    evidence_path: str
    evidence_key: str


@dataclass(frozen=True)
class MoradCfCpFacts:
    """Facts a WP-6 article or explorer may render; nothing else is authoritative."""

    bundle_id: str
    protocol_id: str
    source_repository: str
    source_commit: str
    artifacts_verified: int
    declared_results: tuple[DeclaredResult, ...]


def _pin_text(value: object, label: str) -> str:
    """Return a non-empty pin string, or refuse the malformed field."""
    if not isinstance(value, str) or not value:
        raise PinValidationError(f"pin field '{label}' must be a non-empty string")
    return value


def load_pin(pin_path: Path) -> ApprovedBundlePin:
    """Read the owner approval pin.

    Pre: ``pin_path`` exists. Raises ``PinValidationError`` unless it is an
    object with exactly ``PIN_FIELDS`` (none repeated), non-empty string values, the pinned
    ``schema_version``, and a full 40-character lowercase ``source_commit``.
    """
    try:
        text = pin_path.read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise PinValidationError(f"pin file {pin_path} is not valid UTF-8: {error}") from error
    raw = parse_strict_json(text, f"pin file {pin_path}", PinValidationError)
    if not isinstance(raw, dict):
        raise PinValidationError("pin must be a JSON object")
    unknown = sorted(set(raw) - set(PIN_FIELDS))
    if unknown:
        raise PinValidationError(f"pin has unknown fields: {unknown}")
    missing = sorted(set(PIN_FIELDS) - set(raw))
    if missing:
        raise PinValidationError(f"pin is missing fields: {missing}")
    version = _pin_text(raw["schema_version"], "schema_version")
    if version != PIN_SCHEMA_VERSION:
        raise PinValidationError(f"pin schema_version must be {PIN_SCHEMA_VERSION!r}")
    try:
        commit = require_commit_sha(_pin_text(raw["source_commit"], "source_commit"))
    except ValueError as error:
        raise PinValidationError(str(error)) from error
    return ApprovedBundlePin(
        bundle_id=_pin_text(raw["bundle_id"], "bundle_id"),
        protocol_id=_pin_text(raw["protocol_id"], "protocol_id"),
        source_repository=_pin_text(raw["source_repository"], "source_repository"),
        source_commit=commit,
    )


def _declared_result(entry: Any) -> DeclaredResult:
    """Build one record; ``verify_bundle_dir`` already proved the v1 schema holds."""
    return DeclaredResult(
        name=str(entry["name"]),
        value=float(entry["value"]),
        unit=str(entry["unit"]),
        absolute_tolerance=float(entry["absolute_tolerance"]),
        evidence_path=str(entry["evidence_path"]),
        evidence_key=str(entry["evidence_key"]),
    )


def _require_pinned(label: str, declared: str, approved: str) -> None:
    """Refuse a verified bundle whose declared identity differs from the approval."""
    if declared != approved:
        raise ProvenanceMismatchError(f"bundle {label} {declared!r} != approved {approved!r}")


def ingest_bundle(bundle_root: Path, *, pin_path: Path = DEFAULT_PIN_PATH) -> MoradCfCpFacts:
    """Return the authoritative facts of the pinned CF/CP bundle, or fail closed.

    Post: every returned number was verified by ``verify_bundle_dir`` against
    in-bundle evidence, and the bundle identity equals the owner pin.
    Raises ``BundleNotIngestedError`` when nothing is staged yet,
    ``PinValidationError`` for a malformed pin, ``BundleVerificationError`` for
    divergent bundle bytes, and ``ProvenanceMismatchError`` for a clean bundle
    that is not the approved one.
    """
    if not bundle_root.is_dir():
        raise BundleNotIngestedError(f"no CF/CP bundle staged at {bundle_root}")
    if not pin_path.is_file():
        raise BundleNotIngestedError(f"no approved CF/CP bundle pin at {pin_path}")
    pin = load_pin(pin_path)
    report = verify_bundle_dir(bundle_root)
    manifest = load_manifest(bundle_root)
    _require_pinned("bundle_id", report.bundle_id, pin.bundle_id)
    _require_pinned("protocol_id", str(manifest["protocol_id"]), pin.protocol_id)
    source: dict[str, Any] = manifest["source"]
    _require_pinned("source repository", str(source["repository"]), pin.source_repository)
    _require_pinned("source commit", str(source["commit"]), pin.source_commit)
    return MoradCfCpFacts(
        bundle_id=report.bundle_id,
        protocol_id=str(manifest["protocol_id"]),
        source_repository=str(source["repository"]),
        source_commit=str(source["commit"]),
        artifacts_verified=report.artifacts_verified,
        declared_results=tuple(_declared_result(entry) for entry in manifest["declared_results"]),
    )


def main(argv: list[str] | None = None) -> int:
    """Report the ingested facts. Exit 0 on facts, 1 on refusal, 2 before ingestion."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bundle-dir", type=Path, default=DEFAULT_BUNDLE_ROOT)
    parser.add_argument("--pin-file", type=Path, default=DEFAULT_PIN_PATH)
    parser.add_argument("--json", action="store_true", dest="as_json", help="emit facts as JSON")
    args = parser.parse_args(argv)
    try:
        facts = ingest_bundle(args.bundle_dir, pin_path=args.pin_file)
    except BundleNotIngestedError as error:
        print(f"NOT INGESTED: {error}", file=sys.stderr)
        return 2
    except (MoradIngestError, BundleVerificationError, OSError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    if args.as_json:
        print(json.dumps(asdict(facts), indent=2))
    else:
        print(
            f"CF/CP bundle {facts.bundle_id} ingested: "
            f"{len(facts.declared_results)} results from {facts.source_repository} "
            f"@{facts.source_commit} ({facts.artifacts_verified} artifacts)."
        )
    return 0
