"""Ingest the pinned MORAD CF vs. CP reproducibility bundle (#5915, epic step 3).

The Dec-4 current-state review on #5915 fixes the order: UpstreamDrift produces
the evidence, and AffineDrift ingests exactly one bundle that passes the #5916
verifier at a pinned UpstreamDrift commit. This module is that gate. It invents
no scientific value: every number it returns was checksum-verified inside the
bundle and is additionally refused unless the bundle matches a small
owner-approved pin file (JSON with exactly ``PIN_FIELDS``, including the SHA-256
of the approved manifest bytes; defaults ``DEFAULT_BUNDLE_ROOT`` /
``DEFAULT_PIN_PATH``). Until both are staged, it fails closed.

The CLI lives in ``scripts/ingest_morad_cf_cp_bundle.py``.
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from scripts.pinned_https import require_commit_sha
from scripts.verify_reproducibility_bundle import (
    BundleVerificationError,
    load_manifest,
    manifest_sha256,
    parse_strict_json,
    verify_bundle_dir,
)

PIN_SCHEMA_VERSION = "affinedrift.morad-bundle-pin/v2"
PIN_FIELDS = (
    "schema_version",
    "bundle_id",
    "protocol_id",
    "source_repository",
    "source_commit",
    "manifest_sha256",
)
_SHA256_HEX = re.compile(r"[0-9a-f]{64}")
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BUNDLE_ROOT = REPO_ROOT / "data" / "morad_cf_cp" / "bundle"
DEFAULT_PIN_PATH = REPO_ROOT / "data" / "morad_cf_cp" / "approved_bundle_pin.json"

# The CLI reporting channel; configured per main() call so the streams resolve to
# whatever sys.stdout / sys.stderr the caller owns (#6365).
logger = logging.getLogger(__name__)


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
    manifest_sha256: str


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


def _pin_digest(value: object, label: str) -> str:
    """Return a 64-character lowercase hex SHA-256, or refuse the malformed field."""
    text = _pin_text(value, label)
    if not _SHA256_HEX.fullmatch(text):
        raise PinValidationError(f"pin field '{label}' must be 64 lowercase hex characters")
    return text


def load_pin(pin_path: Path) -> ApprovedBundlePin:
    """Read the owner approval pin.

    Pre: ``pin_path`` exists. Raises ``PinValidationError`` unless it is an
    object with exactly ``PIN_FIELDS`` (none repeated), non-empty string values, the pinned
    ``schema_version``, a full 40-character lowercase ``source_commit``, and a
    64-character lowercase hex ``manifest_sha256``.
    """
    try:
        text = pin_path.read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise PinValidationError(f"pin file {pin_path} is not valid UTF-8: {error}") from error
    raw = parse_strict_json(text, f"pin file {pin_path}", PinValidationError)
    if not isinstance(raw, dict):
        raise PinValidationError("pin must be a JSON object")
    if raw.get("schema_version") != PIN_SCHEMA_VERSION:
        raise PinValidationError(f"pin schema_version must be {PIN_SCHEMA_VERSION!r}")
    unknown = sorted(set(raw) - set(PIN_FIELDS))
    if unknown:
        raise PinValidationError(f"pin has unknown fields: {unknown}")
    missing = sorted(set(PIN_FIELDS) - set(raw))
    if missing:
        raise PinValidationError(f"pin is missing fields: {missing}")
    try:
        commit = require_commit_sha(_pin_text(raw["source_commit"], "source_commit"))
    except ValueError as error:
        raise PinValidationError(str(error)) from error
    return ApprovedBundlePin(
        bundle_id=_pin_text(raw["bundle_id"], "bundle_id"),
        protocol_id=_pin_text(raw["protocol_id"], "protocol_id"),
        source_repository=_pin_text(raw["source_repository"], "source_repository"),
        source_commit=commit,
        manifest_sha256=_pin_digest(raw["manifest_sha256"], "manifest_sha256"),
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
    in-bundle evidence, and the manifest digest and bundle identity equal the
    owner pin. The digest is checked first, so a manifest that differs in both
    is reported as a digest mismatch.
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
    _require_pinned("manifest sha256", manifest_sha256(bundle_root), pin.manifest_sha256)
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


def _configure_cli_logging() -> None:
    """Wire report records to stdout and refusal records to stderr, message-only.

    The pre-push ``no-print-in-src`` hook forbids bare ``print(` in ``src/``, and the
    reporting path of this CLI is its user interface (#6365), so the two handlers
    reproduce the exact stream split the prints had: no level prefix, infos on stdout,
    warnings and above on stderr. Handlers are re-installed on every call so the
    streams resolve late and repeated calls never duplicate a report.
    """
    logger.handlers.clear()
    logger.setLevel(logging.INFO)
    logger.propagate = False
    stdout_handler = logging.StreamHandler(sys.stdout)
    stdout_handler.addFilter(lambda record: record.levelno < logging.WARNING)
    stderr_handler = logging.StreamHandler(sys.stderr)
    stderr_handler.setLevel(logging.WARNING)
    for handler in (stdout_handler, stderr_handler):
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)


def main(argv: list[str] | None = None) -> int:
    """Report the ingested facts. Exit 0 on facts, 1 on refusal, 2 before ingestion."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bundle-dir", type=Path, default=DEFAULT_BUNDLE_ROOT)
    parser.add_argument("--pin-file", type=Path, default=DEFAULT_PIN_PATH)
    parser.add_argument("--json", action="store_true", dest="as_json", help="emit facts as JSON")
    args = parser.parse_args(argv)
    _configure_cli_logging()
    try:
        facts = ingest_bundle(args.bundle_dir, pin_path=args.pin_file)
    except BundleNotIngestedError as error:
        logger.warning("NOT INGESTED: %s", error)
        return 2
    except (MoradIngestError, BundleVerificationError, OSError) as error:
        logger.error("ERROR: %s", error)
        return 1
    if args.as_json:
        logger.info("%s", json.dumps(asdict(facts), indent=2))
    else:
        logger.info(
            "CF/CP bundle %s ingested: %d results from %s @%s (%d artifacts).",
            facts.bundle_id,
            len(facts.declared_results),
            facts.source_repository,
            facts.source_commit,
            facts.artifacts_verified,
        )
    return 0
