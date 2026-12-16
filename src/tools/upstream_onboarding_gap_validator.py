"""Read-only validator for the UpstreamDrift onboarding-gap manifest (Refs #5587).

Each manifest entry says whether an UpstreamDrift capability has an AffineDrift guide
(``covered``), lacks one (``gap``) or sits under a standing hold (``held``). CLI:
``python -m src.tools.upstream_onboarding_gap_validator``; exit 0 pass, 1 findings, 2 contract.
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from src.tools.dbc_contracts import ContractError, ensure, require

logger = logging.getLogger(__name__)

SCHEMA_VERSION = "affinedrift/upstream-onboarding-gap-manifest/v1"
DEFAULT_MANIFEST = Path("data/companion/upstream_onboarding_gap_manifest.json")
LLMS_TXT = "llms.txt"
STATUSES = frozenset({"covered", "gap", "held"})
RATIO_TOLERANCE = 1e-12
SHA_PATTERN = re.compile(r"^[0-9a-f]{40}$")
HOLD_REF_PATTERN = re.compile(r"^#[0-9]+(/#[0-9]+)*$")
STANDING_HOLD_PREFIXES: tuple[str, ...] = (
    "articles/",
    "_quarto.yml",
    "pages/upstreamdrift-engine-protocol.qmd",
    "docs/development/wave-b/findings-index.csv",
    "js/cf-cp-explorer",
    "research/alpha-war/",
)
EXIT_PASS, EXIT_FINDINGS, EXIT_CONTRACT = 0, 1, 2


OnboardingGapContractError = ContractError


@dataclass(frozen=True)
class CapabilityEntry:
    """One UpstreamDrift capability and the guide that teaches it."""

    capability_id: str
    upstream_module_path: str
    onboarding_doc_path: str
    status: str
    hold_ref: str | None
    llms_txt_indexed: bool
    last_audited_sha: str


@dataclass(frozen=True)
class OnboardingManifest:
    """Parsed, contract-checked manifest."""

    pinned_upstream_sha: str
    capabilities: tuple[CapabilityEntry, ...]


@dataclass(frozen=True)
class CoverageSummary:
    """Status counts and float64 ratios that sum to one."""

    total_capabilities: int
    covered_ratio: float
    gap_ratio: float
    held_ratio: float


@dataclass(frozen=True)
class AuditFinding:
    """One audit failure, keyed by capability and rule."""

    capability_id: str
    rule_id: str
    message: str


@dataclass(frozen=True)
class OnboardingAuditReport:
    """Audit result; ``passed`` is true exactly when there are no findings."""

    passed: bool
    summary: CoverageSummary
    findings: tuple[AuditFinding, ...]


def _reject_constant(token: str) -> float:
    """Refuse a JSON ``NaN``/``Infinity`` constant (``parse_constant`` hook)."""
    raise OnboardingGapContractError(f"non-finite JSON constant {token!r} is not allowed")


def _require_sha(value: object, field: str) -> str:
    """Return ``value`` if it is a lowercase 40-hex commit SHA; else raise."""
    require(
        isinstance(value, str) and SHA_PATTERN.fullmatch(value) is not None,
        f"{field} must be a lowercase 40-hex commit SHA, got {value!r}",
    )
    return str(value)


def _require_relative_posix(value: object, field: str) -> str:
    """Return ``value`` if it is a non-empty relative POSIX path with no ``..``."""
    require(isinstance(value, str) and value != "", f"{field} must be a non-empty string")
    path = PurePosixPath(str(value))
    require(
        not path.is_absolute() and ".." not in path.parts and "\\" not in str(value),
        f"{field} {value!r} must be a relative POSIX path without traversal",
    )
    return str(value)


def _parse_entry(raw: object) -> CapabilityEntry:
    """Validate one manifest capability object and build its ``CapabilityEntry``."""
    if not isinstance(raw, dict):
        raise OnboardingGapContractError("each capability must be a JSON object")
    cap_id = raw.get("capability_id")
    require(isinstance(cap_id, str) and cap_id != "", "capability_id must be non-empty")
    status = raw.get("status")
    require(status in STATUSES, f"{cap_id}: status must be one of {sorted(STATUSES)}")
    hold_ref = raw.get("hold_ref")
    if status == "held":
        require(
            isinstance(hold_ref, str) and HOLD_REF_PATTERN.fullmatch(hold_ref) is not None,
            f"{cap_id}: held entries need hold_ref like '#5781/#5620', got {hold_ref!r}",
        )
    else:
        require(hold_ref is None, f"{cap_id}: hold_ref must be null unless status is held")
    indexed = raw.get("llms_txt_indexed")
    require(isinstance(indexed, bool), f"{cap_id}: llms_txt_indexed must be a bool")
    return CapabilityEntry(
        capability_id=str(cap_id),
        upstream_module_path=_require_relative_posix(
            raw.get("upstream_module_path"), f"{cap_id}.upstream_module_path"
        ),
        onboarding_doc_path=_require_relative_posix(
            raw.get("onboarding_doc_path"), f"{cap_id}.onboarding_doc_path"
        ),
        status=str(status),
        hold_ref=hold_ref if isinstance(hold_ref, str) else None,
        llms_txt_indexed=bool(indexed),
        last_audited_sha=_require_sha(raw.get("last_audited_sha"), f"{cap_id}.last_audited_sha"),
    )


def load_onboarding_manifest(manifest_path: Path) -> OnboardingManifest:
    """Parse and contract-check the manifest (REQ-5587-S4-02/03).

    Raises:
        OnboardingGapContractError: on any schema, SHA, status or hold violation.
    """
    require(manifest_path.is_file(), f"manifest {manifest_path} must be a file")
    try:
        payload = json.loads(
            manifest_path.read_text(encoding="utf-8"), parse_constant=_reject_constant
        )
    except json.JSONDecodeError as exc:
        raise OnboardingGapContractError(f"manifest is not valid JSON: {exc}") from exc
    require(isinstance(payload, dict), "manifest root must be a JSON object")
    require(
        payload.get("schema_version") == SCHEMA_VERSION,
        f"schema_version must be {SCHEMA_VERSION!r}",
    )
    pinned = _require_sha(payload.get("pinned_upstream_sha"), "pinned_upstream_sha")
    raw_entries = payload.get("capabilities")
    require(isinstance(raw_entries, list) and raw_entries != [], "capabilities must be non-empty")
    entries = tuple(_parse_entry(raw) for raw in raw_entries)
    ids = [entry.capability_id for entry in entries]
    duplicates = sorted({cap_id for cap_id in ids if ids.count(cap_id) > 1})
    require(not duplicates, f"duplicate capability_id values: {duplicates}")
    return OnboardingManifest(pinned_upstream_sha=pinned, capabilities=entries)


def compute_coverage_summary(manifest: OnboardingManifest) -> CoverageSummary:
    """Return status ratios; they sum to one within 1e-12 (INV-5587-S4-01)."""
    total = len(manifest.capabilities)
    require(total >= 1, "manifest must list at least one capability")
    statuses = [entry.status for entry in manifest.capabilities]
    covered, held = statuses.count("covered"), statuses.count("held")
    gap = total - covered - held
    summary = CoverageSummary(total, covered / total, gap / total, held / total)
    ratio_sum = summary.covered_ratio + summary.gap_ratio + summary.held_ratio
    ensure(
        math.isfinite(ratio_sum) and abs(ratio_sum - 1.0) <= RATIO_TOLERANCE,
        f"coverage ratios must sum to 1, got {ratio_sum!r}",
    )
    return summary


def _llms_routes(doc_path: str) -> tuple[str, str]:
    """Return the source path and rendered ``.html`` route ``llms.txt`` may list."""
    return doc_path, str(PurePosixPath(doc_path).with_suffix(".html"))


def _audit_covered(entry: CapabilityEntry, root: Path, llms_text: str) -> list[AuditFinding]:
    """Check a covered guide stays in the repo, is non-empty and is indexed if claimed."""
    doc = (root / entry.onboarding_doc_path).resolve()
    if not doc.is_relative_to(root):
        return [AuditFinding(entry.capability_id, "GAP-DOC-ESCAPE", f"{doc} leaves repo root")]
    if not doc.is_file() or doc.stat().st_size == 0:
        message = f"covered guide {entry.onboarding_doc_path} is missing or empty"
        return [AuditFinding(entry.capability_id, "GAP-DOC-MISSING", message)]
    routes = _llms_routes(entry.onboarding_doc_path)
    if entry.llms_txt_indexed and not any(route in llms_text for route in routes):
        message = f"{entry.onboarding_doc_path} is marked indexed but absent from {LLMS_TXT}"
        return [AuditFinding(entry.capability_id, "GAP-LLMS-UNINDEXED", message)]
    return []


def _audit_holds(changed_paths: Sequence[str]) -> list[AuditFinding]:
    """Return one finding per changed path under a standing-hold prefix."""
    return [
        AuditFinding("<diff>", "GAP-HOLD-VIOLATION", f"{path} touches standing hold {prefix}")
        for path in changed_paths
        for prefix in STANDING_HOLD_PREFIXES
        if path.replace("\\", "/").startswith(prefix)
    ]


def audit_onboarding_gaps(
    repo_root: Path, manifest_path: Path, changed_paths: Sequence[str] = ()
) -> OnboardingAuditReport:
    """Audit covered guides and the diff against standing holds; writes nothing.

    Postcondition (ENS-5587-S4-01): findings are sorted by (capability_id, rule_id)
    and ``passed`` equals ``not findings``.
    """
    require(repo_root.is_dir(), f"repo_root {repo_root} must be a directory")
    root = repo_root.resolve()
    require(
        manifest_path.resolve().is_relative_to(root),
        f"manifest {manifest_path} must live inside {root}",
    )
    manifest = load_onboarding_manifest(manifest_path)
    summary = compute_coverage_summary(manifest)
    llms_path = root / LLMS_TXT
    llms_text = llms_path.read_text(encoding="utf-8") if llms_path.is_file() else ""
    findings = _audit_holds(changed_paths)
    for entry in manifest.capabilities:
        if entry.status == "covered":
            findings.extend(_audit_covered(entry, root, llms_text))
    ordered = tuple(sorted(findings, key=lambda f: (f.capability_id, f.rule_id, f.message)))
    report = OnboardingAuditReport(passed=not ordered, summary=summary, findings=ordered)
    return report


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point: 0 pass, 1 findings, 2 contract error."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument("--manifest", type=Path, default=None)
    parser.add_argument("--changed-path", action="append", default=[])
    args = parser.parse_args(argv)
    manifest = args.manifest or args.repo_root / DEFAULT_MANIFEST
    try:
        report = audit_onboarding_gaps(args.repo_root, manifest, tuple(args.changed_path))
    except OnboardingGapContractError as exc:
        logger.error("contract error: %s", exc)
        return EXIT_CONTRACT
    for finding in report.findings:
        logger.error("%s %s: %s", finding.rule_id, finding.capability_id, finding.message)
    return EXIT_PASS if report.passed else EXIT_FINDINGS


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    raise SystemExit(main())
