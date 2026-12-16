"""Audit the evidence behind adverse TGM review verdicts (#5923, WP-1 slice).

Abstract-only sources cannot carry a *Contradicted* or *Misapplied physics* verdict. For every
adverse row of a UTF-8 ``claims.csv`` this checks that each ``evidence_refs`` BibTeX key exists
and is tagged full-text (``note``/``keywords``/``access``, no abstract-only or unverified tag);
that ``evidence_artifact`` is an existing in-repo .py/.json/.svg/.png/.pdf/.qmd file with no
ocr/page_photo/scan page token that matches any declared ``artifact_sha256``; and that a quoted
``excerpt`` is at most 25 words. Findings name the claim id and bib key. Metrics are float64
(Python ``float``) and close; ``coverage_ratio`` is 1.0 when there are no adverse rows. A claims
file missing a required column (``claim_id``, ``verdict``, ``evidence_refs``,
``evidence_artifact``) fails closed.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import logging
import math
import numbers
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from src.tools.reference_audit import ENTRY_BLOCK_PATTERN

logger = logging.getLogger(__name__)

ADVERSE_VERDICTS = frozenset({"contradicted", "misapplied physics", "adverse"})
ARTIFACT_SUFFIXES = (".py", ".json", ".svg", ".png", ".pdf", ".qmd")
PAGE_TOKENS = ("ocr", "page_photo", "scan")
ACCESS_FIELDS = ("note", "keywords", "access")
FULL_TEXT_TAG = "full-text"
DISQUALIFYING_TAGS = ("abstract-only", "unverified")
MAX_EXCERPT_WORDS = 25
REQUIRED_COLUMNS = ("claim_id", "verdict", "evidence_refs", "evidence_artifact")
METRIC_KEYS = (
    "total_claims",
    "adverse_count",
    "non_adverse_count",
    "verified_adverse_count",
    "adverse_fraction",
    "coverage_ratio",
)
_SHA256 = re.compile(r"[0-9a-f]{64}")
_FIELD = re.compile(rf"\b({'|'.join(ACCESS_FIELDS)})\s*=\s*", re.IGNORECASE)
_KEY_SPLIT = re.compile(r"[;,]")


class AdverseEvidenceError(ValueError):
    """Raised when the claims input or the audit metrics are malformed."""


@dataclass(frozen=True)
class AdverseEvidenceReport:
    """Per-row findings and the float64 audit metrics."""

    findings: tuple[str, ...]
    metrics: dict[str, float]


def is_adverse(verdict: str) -> bool:
    """Return whether a verdict, trimmed and lowercased, is adverse."""
    return verdict.strip().lower() in ADVERSE_VERDICTS


def _braced_value(text: str, start: int) -> str:
    """Return the ``{...}`` or ``"..."`` field value that begins at ``start``."""
    if start >= len(text) or text[start] not in '{"':
        return ""
    if text[start] == '"':
        end = text.find('"', start + 1)
        return text[start + 1 : end if end != -1 else len(text)]
    depth = 0
    for index in range(start, len(text)):
        depth += {"{": 1, "}": -1}.get(text[index], 0)
        if depth == 0:
            return text[start + 1 : index]
    return text[start + 1 :]


def load_bib_access(bib_paths: Iterable[Path]) -> dict[str, bool]:
    """Map every BibTeX key to whether its access metadata says full-text."""
    access: dict[str, bool] = {}
    for path in bib_paths:
        text = path.read_text(encoding="utf-8")
        for match in ENTRY_BLOCK_PATTERN.finditer(text):
            block = match.group(2)
            tags = " ".join(
                _braced_value(block, field.end()).lower() for field in _FIELD.finditer(block)
            )
            disqualified = any(tag in tags for tag in DISQUALIFYING_TAGS)
            access[match.group(1).strip()] = FULL_TEXT_TAG in tags and not disqualified
    return access


def _bib_findings(claim_id: str, refs: str, access: Mapping[str, bool]) -> list[str]:
    """Return findings for the BibTeX keys cited by one adverse claim."""
    keys = [key.strip() for key in _KEY_SPLIT.split(refs) if key.strip()]
    if not keys:
        return [f"{claim_id}: adverse verdict cites no BibTeX key"]
    findings: list[str] = []
    for key in keys:
        if key not in access:
            findings.append(f"{claim_id}: bib key {key} is missing from the bib files")
        elif not access[key]:
            findings.append(
                f"{claim_id}: bib key {key} is not full-text (abstract-only/unverified)"
            )
    return findings


def _artifact_findings(claim_id: str, row: Mapping[str, str], root: Path) -> list[str]:
    """Return findings for one adverse claim's evidence artifact."""
    raw = (row.get("evidence_artifact") or "").strip()
    if not raw:
        return [f"{claim_id}: adverse verdict has no evidence_artifact"]
    lowered = raw.lower()
    if not lowered.endswith(ARTIFACT_SUFFIXES):
        return [f"{claim_id}: evidence_artifact {raw} has a disallowed extension"]
    tokens = set(re.split(r"[^a-z0-9_]+", lowered)) | set(re.split(r"[^a-z0-9]+", lowered))
    if hit := [token for token in PAGE_TOKENS if token in tokens]:
        return [f"{claim_id}: evidence_artifact {raw} carries page token {hit[0]}"]
    resolved_root = root.resolve()
    path = (resolved_root / raw).resolve()
    if not path.is_relative_to(resolved_root):
        return [f"{claim_id}: evidence_artifact {raw} is outside the repo root"]
    if not path.is_file():
        return [f"{claim_id}: evidence_artifact {raw} does not exist"]
    declared = (row.get("artifact_sha256") or "").strip()
    if declared and not _SHA256.fullmatch(declared):
        return [f"{claim_id}: artifact_sha256 must be lowercase 64-hex, got {declared}"]
    if declared and hashlib.sha256(path.read_bytes()).hexdigest() != declared:
        return [f"{claim_id}: evidence_artifact {raw} sha256 mismatch"]
    return []


def _excerpt_findings(claim_id: str, row: Mapping[str, str]) -> list[str]:
    """Return a finding when the quoted excerpt exceeds the word limit."""
    words = (row.get("excerpt") or "").split()
    if len(words) > MAX_EXCERPT_WORDS:
        return [f"{claim_id}: excerpt has {len(words)} words; at most 25 words may be quoted"]
    return []


def _as_float64(name: str, value: object) -> float:
    """Convert a metric to a float64 (Python ``float``), rejecting bool, NaN and inf first."""
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        raise AdverseEvidenceError(f"{name} must be a real number, got {value!r}")
    if not math.isfinite(value):
        raise AdverseEvidenceError(f"{name} must be finite, got {value!r}")
    return float(value)


def verify_metrics(metrics: Mapping[str, object]) -> dict[str, float]:
    """Return the metrics as float64 after checking that they close."""
    values = {key: _as_float64(key, metrics.get(key)) for key in METRIC_KEYS}
    if values["adverse_count"] + values["non_adverse_count"] != values["total_claims"]:
        raise AdverseEvidenceError(
            "adverse_count + non_adverse_count must equal total_claims, got "
            f"{values['adverse_count']} + {values['non_adverse_count']} != {values['total_claims']}"
        )
    if not 0.0 <= values["verified_adverse_count"] <= values["adverse_count"]:
        raise AdverseEvidenceError("verified_adverse_count must lie in [0, adverse_count]")
    for ratio in ("adverse_fraction", "coverage_ratio"):
        if not 0.0 <= values[ratio] <= 1.0:
            raise AdverseEvidenceError(f"{ratio} must lie in [0, 1], got {values[ratio]}")
    return values


def audit_adverse_evidence(
    claims_csv: Path, bib_paths: Sequence[Path], root: Path
) -> AdverseEvidenceReport:
    """Audit every adverse claim and return findings with closed float64 metrics."""
    with claims_csv.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = [name for name in REQUIRED_COLUMNS if name not in (reader.fieldnames or ())]
        if missing:
            raise AdverseEvidenceError(
                f"{claims_csv} is missing required column(s): {', '.join(missing)}"
            )
        rows = list(reader)
    if not rows:
        raise AdverseEvidenceError(f"{claims_csv} has no claims")
    access = load_bib_access(bib_paths)
    findings: list[str] = []
    adverse = verified = 0
    for row in rows:
        if not is_adverse(row.get("verdict") or ""):
            continue
        adverse += 1
        claim_id = (row.get("claim_id") or "").strip() or "<no claim_id>"
        row_findings = [
            *_bib_findings(claim_id, row.get("evidence_refs") or "", access),
            *_artifact_findings(claim_id, row, root),
            *_excerpt_findings(claim_id, row),
        ]
        verified += not row_findings
        findings.extend(row_findings)
    total = len(rows)
    counts = (total, adverse, total - adverse, verified, adverse / total)
    ratio = verified / adverse if adverse else 1.0
    metrics = verify_metrics(dict(zip(METRIC_KEYS, (*counts, ratio), strict=True)))
    return AdverseEvidenceReport(tuple(findings), metrics)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI: exit 0 when every adverse claim is verified and 1 otherwise."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--claims", type=Path, required=True)
    parser.add_argument("--bib", type=Path, action="append", required=True)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)
    try:
        report = audit_adverse_evidence(args.claims, args.bib, args.root)
    except (AdverseEvidenceError, OSError, csv.Error) as exc:
        logger.error("TGM adverse evidence audit failed: %s", exc)
        return 1
    for finding in report.findings:
        logger.error("%s", finding)
    logger.info("TGM adverse evidence metrics: %s", report.metrics)
    return 1 if report.findings else 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    raise SystemExit(main())
