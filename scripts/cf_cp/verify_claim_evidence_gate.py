#!/usr/bin/env python3
"""Read-only gate binding CF/CP claims to a #5916-verified bundle; contracts survive -O (#5915).

Exit status: 0 when every claim is bound to the verified bundle, 1 on a gate failure,
2 on a malformed claims or bundle contract.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from scripts import verify_reproducibility_bundle as bundle_verifier

CLAIMS_SCHEMA_VERSION = "affinedrift.cf-cp-claim-evidence/v1"
UPSTREAM_REPOSITORY = "D-sorganization/UpstreamDrift"
HOLM_ARTIFACT = "artifacts/wp3_holm_inference.json"
QUALIFICATION_ARTIFACT = "artifacts/wp4_perturbation_qualification.json"
QUALIFICATION_BUDGET = "cf_cp_qualification"
DEFAULT_ATOL = 1e-12
HOLM_ATOL = 1e-15
NUMERIC_FIELDS = ("point_estimate", "effect_size", "ci_lower", "ci_upper")
LEAK_PATTERNS = (re.compile(r"\bth_[0-9a-f]{12}\b"), re.compile(r"\bzvcf\s*(?:/\s*1\b|\()"))


class ClaimEvidenceGateError(ValueError):
    """Base class for every fail-closed claim gate outcome."""


class ClaimContractError(ClaimEvidenceGateError):
    """The claim manifest itself is malformed (exit 2)."""


class ClaimBundleLockError(ClaimEvidenceGateError):
    """Claims are not cryptographically bound to the verified bundle."""


class ClaimNumericDriftError(ClaimEvidenceGateError):
    """A claimed number differs from its bundle evidence beyond ``atol``."""


class ClaimInferenceMismatchError(ClaimEvidenceGateError):
    """Holm parity or the significance/zero-crossing rule is violated."""


class ClaimQualificationError(ClaimEvidenceGateError):
    """An H2 claim lacks a passed perturbation qualification or model label."""


class ClaimHygieneError(ClaimEvidenceGateError):
    """A claim summary leaks a panel id or a deprecated unary zvcf token."""


@dataclass(frozen=True)
class ClaimEvidenceGateReport:
    """Outcome of a passing gate run; drifts are finite float64 maxima."""

    ok: bool
    bundle_manifest_sha256: str
    upstream_commit: str
    checked_claims: int
    max_numeric_drift: float
    max_holm_drift: float


def _load_strict_json(path: Path) -> dict[str, Any]:
    """Decode strict UTF-8 JSON, rejecting NaN/Infinity, repeated keys and non-objects."""
    try:
        text = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as error:
        raise ClaimContractError(f"{path} is not strict UTF-8 JSON: {error}") from error
    document = bundle_verifier.parse_strict_json(text, str(path), ClaimContractError)
    if not isinstance(document, dict):
        raise ClaimContractError(f"{path} must hold a JSON object")
    return document


def _require_finite_float64(value: Any, name: str) -> float:
    """Reject bool/complex/None/str/NaN/Inf before any float coercion."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ClaimContractError(f"{name} must be a real number, got {type(value).__name__}")
    try:
        number = float(value)
    except OverflowError as error:
        raise ClaimContractError(f"{name} must be finite: integer exceeds float64") from error
    if not math.isfinite(number):
        raise ClaimContractError(f"{name} must be finite, got {number!r}")
    return number


def _resolve_dotted_key(document: Any, dotted_key: str, label: str) -> Any:
    node = document
    for part in dotted_key.split("."):
        if not isinstance(node, dict) or part not in node:
            raise ClaimBundleLockError(f"{label}: evidence key '{dotted_key}' is missing")
        node = node[part]
    return node


def _load_verified_bundle_index(bundle_dir: Path) -> dict[str, Any]:
    """Delegate integrity to the #5916 verifier, then pin upstream provenance."""
    try:
        bundle_verifier.verify_bundle_dir(bundle_dir)
        manifest = bundle_verifier.load_manifest(bundle_dir)
    except bundle_verifier.BundleVerificationError as error:
        raise ClaimBundleLockError(f"bundle failed verification: {error}") from error
    source = manifest["source"]
    if source["repository"] != UPSTREAM_REPOSITORY:
        raise ClaimBundleLockError(f"bundle source must be {UPSTREAM_REPOSITORY}")
    return {
        "manifest_sha256": hashlib.sha256(
            (bundle_dir / bundle_verifier.MANIFEST_NAME).read_bytes()
        ).hexdigest(),
        "commit": source["commit"],
        "artifacts": {entry["path"]: entry["sha256"] for entry in manifest["artifacts"]},
        "root": bundle_dir,
    }


def _artifact_document(index: dict[str, Any], path: str, label: str) -> Any:
    if path not in index["artifacts"]:
        raise ClaimBundleLockError(f"{label}: '{path}' is not an indexed bundle artifact")
    try:
        return _load_strict_json(index["root"] / path)
    except ClaimContractError as error:
        raise ClaimBundleLockError(f"{label}: unreadable artifact {path}: {error}") from error


def _verify_claim_lock(claim: dict[str, Any], index: dict[str, Any]) -> None:
    claim_id = claim["claim_id"]
    path = claim.get("evidence_path")
    if not isinstance(path, str) or path not in index["artifacts"]:
        raise ClaimBundleLockError(f"{claim_id}: evidence_path {path!r} is not indexed")
    if claim.get("artifact_sha256") != index["artifacts"][path]:
        raise ClaimBundleLockError(f"{claim_id}: artifact_sha256 differs from manifest entry")


def _verify_claim_contract(claim: dict[str, Any], label: str) -> dict[str, float]:
    numbers = {
        name: _require_finite_float64(claim.get(name), f"{label}.{name}") for name in NUMERIC_FIELDS
    }
    confidence = _require_finite_float64(claim.get("confidence_level"), f"{label}.confidence_level")
    if not 0.0 < confidence < 1.0:
        raise ClaimContractError(f"{label}: confidence_level must lie in (0, 1)")
    if claim.get("hypothesis_tier") not in ("H1", "H2"):
        raise ClaimContractError(f"{label}: hypothesis_tier must be H1 or H2")
    if not isinstance(claim.get("claims_significant"), bool):
        raise ClaimContractError(f"{label}: claims_significant must be a strict bool")
    if not numbers["ci_lower"] <= numbers["point_estimate"] <= numbers["ci_upper"]:
        raise ClaimContractError(f"{label}: requires ci_lower <= point_estimate <= ci_upper")
    return numbers


def _verify_numeric_parity(
    claim: dict[str, Any], numbers: dict[str, float], index: dict[str, Any], atol: float
) -> float:
    label = claim["claim_id"]
    document = _artifact_document(index, claim["evidence_path"], label)
    record = _resolve_dotted_key(document, str(claim.get("evidence_key", "")), label)
    drift = 0.0
    for name, claimed in numbers.items():
        recorded = _require_finite_float64(_resolve_dotted_key(record, name, label), name)
        drift = max(drift, abs(claimed - recorded))
    if drift > atol:
        raise ClaimNumericDriftError(f"{label}: numeric drift {drift!r} exceeds atol {atol!r}")
    return drift


def _verify_holm_binding(
    claim: dict[str, Any], numbers: dict[str, float], index: dict[str, Any]
) -> float:
    label = claim["claim_id"]
    endpoint = claim.get("holm_endpoint")
    if endpoint is None:
        if claim.get("claims_significant") is True:
            raise ClaimInferenceMismatchError(f"{label}: significance needs a holm_endpoint")
        return 0.0
    holm_key = f"endpoints.{endpoint}"
    if (claim["evidence_path"], claim.get("evidence_key")) != (HOLM_ARTIFACT, holm_key):
        raise ClaimInferenceMismatchError(f"{label}: evidence must be {HOLM_ARTIFACT}:{holm_key}")
    record = _resolve_dotted_key(_artifact_document(index, HOLM_ARTIFACT, label), holm_key, label)
    claimed_p = _require_finite_float64(claim.get("p_adj"), f"{label}.p_adj")
    recorded_p = _require_finite_float64(_resolve_dotted_key(record, "adjusted_p", label), "p")
    drift = abs(claimed_p - recorded_p)
    if drift > HOLM_ATOL:
        raise ClaimInferenceMismatchError(f"{label}: p_adj drift {drift!r} exceeds {HOLM_ATOL}")
    rejected = _resolve_dotted_key(record, "rejected", label)
    if not isinstance(rejected, bool):
        raise ClaimInferenceMismatchError(f"{label}: Holm 'rejected' must be a strict bool")
    if claim.get("claims_significant") is True:
        if rejected is not True:
            raise ClaimInferenceMismatchError(f"{label}: significant claim but Holm not rejected")
        if numbers["ci_lower"] <= 0.0 <= numbers["ci_upper"]:
            raise ClaimInferenceMismatchError(f"{label}: significant claim CI includes 0.0")
    return drift


def _verify_h2_and_hygiene(claim: dict[str, Any], index: dict[str, Any]) -> None:
    label = claim["claim_id"]
    summary = claim.get("summary")
    if not isinstance(summary, str) or not summary:
        raise ClaimContractError(f"{label}: summary must be a non-empty string")
    if any(pattern.search(summary) for pattern in LEAK_PATTERNS):
        raise ClaimHygieneError(f"{label}: summary leaks a panel id or unary zvcf token")
    if claim.get("hypothesis_tier") != "H2":
        return
    qualification = _artifact_document(index, QUALIFICATION_ARTIFACT, label)
    passed = _resolve_dotted_key(qualification, "passed", label) is True
    if not passed or _resolve_dotted_key(qualification, "budget", label) != QUALIFICATION_BUDGET:
        raise ClaimQualificationError(f"{label}: H2 requires a passed {QUALIFICATION_BUDGET}")
    if claim.get("model_conditioned_label") is not True:
        raise ClaimQualificationError(f"{label}: H2 requires model_conditioned_label: true")


def _load_claims(document: dict[str, Any]) -> tuple[list[dict[str, Any]], float]:
    if document.get("schema_version") != CLAIMS_SCHEMA_VERSION:
        raise ClaimContractError(f"schema_version must be {CLAIMS_SCHEMA_VERSION}")
    atol = _require_finite_float64(document.get("atol", DEFAULT_ATOL), "atol")
    if not 0.0 <= atol <= DEFAULT_ATOL:  # claims may tighten, never loosen, the tolerance
        raise ClaimContractError(f"atol must lie in [0.0, {DEFAULT_ATOL}]")
    claims = document.get("claims")
    if not isinstance(claims, list) or not claims or not all(isinstance(c, dict) for c in claims):
        raise ClaimContractError("claims must be a non-empty list of objects")
    ids = [claim.get("claim_id") for claim in claims]
    if not all(isinstance(i, str) and i for i in ids) or len(set(ids)) != len(ids):
        raise ClaimContractError("claim_id values must be unique non-empty strings")
    return claims, atol


def verify_claim_evidence_gate(bundle_dir: Path, claims_path: Path) -> ClaimEvidenceGateReport:
    """Verify every claim against the pinned bundle; raise a typed error on failure."""
    claims_doc = _load_strict_json(claims_path)
    claims, atol = _load_claims(claims_doc)
    index = _load_verified_bundle_index(bundle_dir)
    if claims_doc.get("bundle_manifest_sha256") != index["manifest_sha256"]:
        raise ClaimBundleLockError("bundle_manifest_sha256 does not match the bundle manifest")
    if claims_doc.get("upstream_commit") != index["commit"]:
        raise ClaimBundleLockError("upstream_commit does not match the bundle source commit")
    for claim in claims:
        _verify_claim_lock(claim, index)
    numeric_drift = holm_drift = 0.0
    for claim in claims:
        numbers = _verify_claim_contract(claim, claim["claim_id"])
        numeric_drift = max(numeric_drift, _verify_numeric_parity(claim, numbers, index, atol))
        holm_drift = max(holm_drift, _verify_holm_binding(claim, numbers, index))
        _verify_h2_and_hygiene(claim, index)
    pins = (index["manifest_sha256"], index["commit"])
    return ClaimEvidenceGateReport(True, *pins, len(claims), numeric_drift, holm_drift)


def main(argv: list[str] | None = None) -> int:
    """CLI: print a JSON report; exit 0 pass, 1 gate failure, 2 contract error."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-dir", type=Path, required=True)
    parser.add_argument("--claims", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = verify_claim_evidence_gate(args.bundle_dir, args.claims)
    except (ClaimContractError, OSError) as error:
        print(f"CONTRACT ERROR: {error}", file=sys.stderr)
        return 2
    except ClaimEvidenceGateError as error:
        print(f"GATE FAILURE: {error}", file=sys.stderr)
        return 1
    print(json.dumps(asdict(report), sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
