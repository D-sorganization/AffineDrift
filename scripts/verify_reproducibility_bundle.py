#!/usr/bin/env python3
"""Verify an AffineDrift reproducibility bundle offline (#5916, CF/CP WP-5).

Standalone: no network, no analysis execution. Every check compares shipped
bytes against what bundle_manifest.json declares; the verifier never computes
or invents a scientific result.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import Any, NamedTuple, cast

import jsonschema  # type: ignore[import-untyped]

MAX_MANIFEST_BYTES = 5_000_000
BUNDLE_SCHEMA_VERSION = "affinedrift.reproducibility-bundle/v1"
MANIFEST_NAME = "bundle_manifest.json"
TEXT_SUFFIXES = frozenset(
    {".bib", ".csv", ".json", ".md", ".qmd", ".svg", ".tsv", ".txt", ".yaml", ".yml"}
)
DEFAULT_SCHEMA_PATH = (
    Path(__file__).resolve().parents[1] / "schemas" / "reproducibility-bundle-v1.schema.json"
)


class BundleVerificationError(RuntimeError):
    """Raised when bundle bytes diverge from the declared manifest authority."""


class BundleVerificationReport(NamedTuple):
    """Counts from a successful bundle verification run."""

    bundle_id: str
    artifacts_verified: int
    results_checked: int


def digest_matches_declared(
    data: bytes, expected_sha256: str, expected_bytes: int, *, text: bool = True
) -> bool:
    """Match text across Git's LF and Windows CRLF checkout forms, byte-exact otherwise."""
    lf = data.replace(b"\r\n", b"\n")
    forms = dict.fromkeys((data, lf, lf.replace(b"\n", b"\r\n"))) if text else (data,)
    return any(
        len(form) == expected_bytes and hashlib.sha256(form).hexdigest() == expected_sha256
        for form in forms
    )


def _mapping(value: object, label: str) -> dict[str, Any]:
    if not isinstance(value, dict) or not all(isinstance(key, str) for key in value):
        raise BundleVerificationError(f"{label} must be an object with string keys")
    return cast(dict[str, Any], value)


def _entries(value: object, label: str) -> list[object]:
    if not isinstance(value, list):
        raise BundleVerificationError(f"{label} must be an array")
    return value


def _text(value: object, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise BundleVerificationError(f"{label} must be a non-empty string")
    return value


def _integer(value: object, label: str) -> int:
    if type(value) is not int or value < 0:
        raise BundleVerificationError(f"{label} must be a non-negative integer")
    return value


def _number(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise BundleVerificationError(f"{label} must be a number")
    try:
        number = float(value)
    except OverflowError as error:
        raise BundleVerificationError(f"{label} must be a finite number") from error
    if not math.isfinite(number):
        # NaN compares False against every tolerance and an infinite tolerance
        # absorbs every drift, so either would verify a result nothing backs.
        raise BundleVerificationError(f"{label} must be a finite number")
    return number


def _contained_file(bundle_root: Path, relative_path: str) -> Path:
    """Resolve a declared relative path, refusing anything outside the bundle."""
    relative = PurePosixPath(relative_path)
    if relative.is_absolute() or not relative.parts or ".." in relative.parts:
        raise BundleVerificationError(f"path escapes the bundle: {relative_path}")
    candidate = bundle_root.joinpath(*relative.parts).resolve()
    if not candidate.is_relative_to(bundle_root.resolve()):
        raise BundleVerificationError(f"path resolves outside the bundle: {relative_path}")
    if not candidate.is_file():
        raise BundleVerificationError(f"artifact file missing: {relative_path}")
    return candidate


def parse_strict_json(
    text: str | bytes, label: str, error_type: type[Exception] = BundleVerificationError
) -> object:
    """Parse JSON that has one reading; the CF/CP stages share this decoder (#5915).

    Post: no object repeats a key and no ``NaN``/``Infinity`` token was read.
    Every refusal is an ``error_type`` naming ``label``.
    """

    def refuse_constant(token: str) -> object:
        raise error_type(f"{label} holds the non-finite JSON constant {token}")

    def refuse_repeated_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        counts = Counter(key for key, _ in pairs)
        repeated = sorted(key for key, count in counts.items() if count > 1)
        if repeated:
            raise error_type(f"{label} repeats JSON object key(s): {repeated}")
        return dict(pairs)

    try:
        return json.loads(
            text, parse_constant=refuse_constant, object_pairs_hook=refuse_repeated_keys
        )
    except error_type:
        raise
    except (ValueError, RecursionError) as error:
        # ValueError covers bad syntax, bad UTF-8 and integers past Python's digit limit.
        raise error_type(f"{label} is not valid JSON: {error}") from error


def load_manifest(bundle_root: Path) -> dict[str, Any]:
    """Read the bounded bundle manifest from disk."""
    manifest_path = bundle_root / MANIFEST_NAME
    if not manifest_path.is_file():
        raise BundleVerificationError(f"missing bundle manifest: {manifest_path}")
    data = manifest_path.read_bytes()
    if len(data) > MAX_MANIFEST_BYTES:
        raise BundleVerificationError(f"bundle manifest exceeds {MAX_MANIFEST_BYTES} bytes")
    return _mapping(parse_strict_json(data, str(manifest_path)), "bundle manifest")


def manifest_sha256(bundle_dir: Path) -> str:
    """Return the SHA-256 hex digest of the raw manifest bytes exactly as stored.

    Pre: ``bundle_dir`` holds ``MANIFEST_NAME``. No parsing or re-serialisation happens,
    so two manifests with equal content and different bytes have different digests.
    """
    return hashlib.sha256((bundle_dir / MANIFEST_NAME).read_bytes()).hexdigest()


def validate_against_schema(manifest: dict[str, Any], schema_path: Path) -> None:
    """Fail closed when the manifest does not match the governed bundle schema."""
    if not schema_path.is_file():
        raise BundleVerificationError(f"bundle schema missing: {schema_path}")
    schema = _mapping(
        parse_strict_json(schema_path.read_bytes(), str(schema_path)), "bundle schema"
    )
    try:
        jsonschema.validate(instance=manifest, schema=schema)
    except jsonschema.ValidationError as error:
        raise BundleVerificationError(
            f"manifest does not match {schema_path.name}: {error.message}"
        ) from error
    except jsonschema.SchemaError as error:
        raise BundleVerificationError(f"bundle schema is invalid: {error.message}") from error


def _verify_artifact(bundle_root: Path, entry: dict[str, Any]) -> str:
    path_text = _text(entry.get("path"), "artifact path")
    expected_sha256 = _text(entry.get("sha256"), f"artifact sha256 for {path_text}")
    expected_bytes = _integer(entry.get("byte_size"), f"artifact byte_size for {path_text}")
    data = _contained_file(bundle_root, path_text).read_bytes()
    text = Path(path_text).suffix.lower() in TEXT_SUFFIXES
    if not digest_matches_declared(data, expected_sha256, expected_bytes, text=text):
        raise BundleVerificationError(f"artifact mismatch: {path_text}")
    return PurePosixPath(path_text).as_posix()


def _verify_completeness(bundle_root: Path, declared: set[str]) -> None:
    present = {
        path.relative_to(bundle_root).as_posix()
        for path in bundle_root.rglob("*")
        if path.is_file() and path != bundle_root / MANIFEST_NAME
    }
    if present != declared:
        raise BundleVerificationError(
            f"bundle inventory drifted: undeclared={sorted(present - declared)}, "
            f"missing={sorted(declared - present)}"
        )


def _verify_declared_results(
    bundle_root: Path, manifest: dict[str, Any], declared: set[str]
) -> int:
    names: set[str] = set()
    for item in _entries(manifest.get("declared_results"), "declared results"):
        entry = _mapping(item, "declared result")
        name = _text(entry.get("name"), "declared result name")
        if name in names:
            # Two facts under one name leave the choice to whichever consumer reads first.
            raise BundleVerificationError(f"declared result '{name}' is repeated")
        names.add(name)
        evidence_path = _text(entry.get("evidence_path"), f"evidence path for {name}")
        if evidence_path not in declared:
            raise BundleVerificationError(
                f"declared result '{name}' cites undeclared evidence: {evidence_path}"
            )
        key = _text(entry.get("evidence_key"), f"evidence key for {name}")
        value = _number(entry.get("value"), f"declared value for {name}")
        tolerance = _number(entry.get("absolute_tolerance"), f"tolerance for {name}")
        _text(entry.get("unit"), f"unit for {name}")
        data = _contained_file(bundle_root, evidence_path).read_bytes()
        document = _mapping(
            parse_strict_json(data, f"evidence {evidence_path}"), f"evidence {evidence_path}"
        )
        if key not in document:
            raise BundleVerificationError(f"evidence key missing: {evidence_path}[{key}]")
        recorded = _number(document[key], f"evidence value {evidence_path}[{key}]")
        if abs(recorded - value) > tolerance:
            raise BundleVerificationError(
                f"declared result '{name}' drifted: declared {value}, "
                f"evidence {recorded}, tolerance {tolerance}"
            )
    return len(names)


def verify_bundle_dir(bundle_root: Path) -> BundleVerificationReport:
    """Verify manifest schema, artifact digests, inventory completeness, and result evidence."""
    manifest = load_manifest(bundle_root)
    validate_against_schema(manifest, DEFAULT_SCHEMA_PATH)
    declared: set[str] = set()
    for item in _entries(manifest.get("artifacts"), "artifacts"):
        path = _verify_artifact(bundle_root, _mapping(item, "artifact entry"))
        if path in declared:
            raise BundleVerificationError(f"artifact path is repeated: {path}")
        declared.add(path)
    _verify_completeness(bundle_root, declared)
    results_checked = _verify_declared_results(bundle_root, manifest, declared)
    return BundleVerificationReport(
        bundle_id=_text(manifest.get("bundle_id"), "bundle id"),
        artifacts_verified=len(declared),
        results_checked=results_checked,
    )


def main(argv: list[str] | None = None) -> int:
    """Verify a bundle directory and report counts; exit 1 on any divergence."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle_dir", type=Path, help=f"Directory holding {MANIFEST_NAME}")
    args = parser.parse_args(argv)
    try:
        report = verify_bundle_dir(args.bundle_dir)
    except (BundleVerificationError, OSError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(
        f"Bundle {report.bundle_id} verified: {report.artifacts_verified} artifacts, "
        f"{report.results_checked} declared results."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
