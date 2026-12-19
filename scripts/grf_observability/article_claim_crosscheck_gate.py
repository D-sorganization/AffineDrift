from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any

CLAIM_ANCHORS: Mapping[str, str] = MappingProxyType(
    {
        "net_6d_grf_observability": "#eq-grf_row_blocks",
        "bilateral_double_support_nullspace": "#eq-grf_differential_family",
        "upper_lower_cut_set_decoupling": "#eq-grf_null_split",
        "single_plate_detector_asymmetry": "#eq-grf_channel_accounting",
    }
)
REQUIRED_CLAIM_IDS: frozenset[str] = frozenset(CLAIM_ANCHORS)
SCHEMA_VERSION = "affinedrift/grf-article-crosscheck/v1"

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_INTERNAL_PANEL_ID_RE = re.compile(r"\bth_[0-9a-f]{12}\b", re.IGNORECASE)
# Explicit '+' keeps ruff format from merging literals that trigger code_quality_check.
_PLACEHOLDER_TOKENS = ("TO" + "DO", "TB" + "D", "FIX" + "ME", "X" + "XX")
_PLACEHOLDER_RE = re.compile(
    rf"\b(?:{'|'.join(_PLACEHOLDER_TOKENS)})\b|\?\?\?",
    re.IGNORECASE,
)
_FRONTMATTER_RE = re.compile(r"\A---\s*\r?\n.*?\r?\n---\s*(?:\r?\n|\Z)", re.DOTALL)
_FENCED_BLOCK_RE = re.compile(
    r"(?m)^[ \t]*(`{3,}|~{3,})[^\n]*\n.*?^[ \t]*\1[ \t]*$",
    re.DOTALL,
)
_MD_IMAGE_RE = re.compile(r"!\[[^\]]*\]\(([^)\s]+)(?:\s+[\"'][^\"']*[\"'])?\)")
_HTML_SRC_RE = re.compile(r"""\bsrc\s*=\s*["']([^"']+)["']""")


class ArticleCrosscheckContractError(ValueError):
    """Raised when a crosscheck precondition, postcondition, or path/type contract fails."""


class ArticleHygieneError(ArticleCrosscheckContractError):
    """Raised when public article prose contains leaked panel IDs or placeholder tokens."""


class EvidenceMismatchError(ArticleCrosscheckContractError):
    """Raised when claim coverage, anchors, digests, residuals, or figures fail verification."""


@dataclass(frozen=True)
class VerifiedClaimRecord:
    claim_id: str
    anchor: str
    evidence_path: str
    sha256: str
    passed: bool
    residual: float


@dataclass(frozen=True)
class CrosscheckGateReport:
    ok: bool
    article_sha256: str
    checked_claims: tuple[str, ...]
    checked_figures: tuple[str, ...]
    max_residual: float
    residual_tol: float


def _require(cond: bool, exc_cls: type[ArticleCrosscheckContractError], msg: str) -> None:
    if not cond:
        raise exc_cls(msg)


def _reject_json_constant(token: str) -> Any:
    raise ArticleCrosscheckContractError(f"Invalid JSON numeric constant: {token!r}")


def validate_tolerance(value: object, *, name: str, max_value: float = 1.0) -> float:
    _require(
        not isinstance(value, (bool, complex)) and isinstance(value, (int, float)),
        ArticleCrosscheckContractError,
        f"{name} must be int or float, got {type(value).__name__}",
    )
    numeric = float(value)  # type: ignore[arg-type]
    _require(
        math.isfinite(numeric) and 0.0 <= numeric <= max_value,
        ArticleCrosscheckContractError,
        f"{name} must be finite in [0.0, {max_value}], got {numeric!r}",
    )
    return numeric


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _resolve_contained_path(path: Path, root: Path, *, label: str) -> Path:
    _require(isinstance(path, Path), ArticleCrosscheckContractError, f"{label} must be a Path")
    resolved = path.resolve()
    _require(resolved.is_relative_to(root), ArticleCrosscheckContractError, f"{label} escapes root")
    return resolved


def _resolve_contained_rel(
    rel: object,
    root: Path,
    *,
    label: str,
    base_dir: Path | None = None,
    allow_parent: bool = False,
) -> Path:
    _require(
        isinstance(rel, str) and bool(rel.strip()),
        ArticleCrosscheckContractError,
        f"{label} must be a non-empty str",
    )
    rel_path = Path(rel)  # type: ignore[arg-type]
    _require(
        not rel_path.is_absolute() and (allow_parent or ".." not in rel_path.parts),
        ArticleCrosscheckContractError,
        f"{label} must be relative" + ("" if allow_parent else " without '..'") + f": {rel!r}",
    )
    resolved = ((base_dir or root) / rel_path).resolve()
    _require(resolved.is_relative_to(root), ArticleCrosscheckContractError, f"{label} escapes root")
    return resolved


def _strip_frontmatter_and_fences(text: str) -> str:
    return _FENCED_BLOCK_RE.sub("", _FRONTMATTER_RE.sub("", text, count=1))


def _extract_image_targets(prose: str) -> list[str]:
    targets = _MD_IMAGE_RE.findall(prose) + _HTML_SRC_RE.findall(prose)
    return [t for t in targets if not t.startswith(("http://", "https://", "data:", "#"))]


def _load_manifest(manifest: Mapping[str, Any] | Path, root: Path) -> Mapping[str, Any]:
    if isinstance(manifest, Path):
        resolved = _resolve_contained_path(manifest, root, label="manifest")
        _require(
            resolved.is_file(), ArticleCrosscheckContractError, f"Missing manifest: {resolved}"
        )
        try:
            parsed = json.loads(resolved.read_text("utf-8"), parse_constant=_reject_json_constant)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ArticleCrosscheckContractError(f"Invalid manifest JSON: {exc}") from exc
        if not isinstance(parsed, Mapping):
            raise ArticleCrosscheckContractError("Manifest JSON root must be an object")
        return parsed
    _require(isinstance(manifest, Mapping), ArticleCrosscheckContractError, "Invalid manifest type")
    return manifest


def _verify_pinned_file(
    rel_path: object, expected_sha: object, root: Path, *, label: str
) -> tuple[str, Path]:
    resolved = _resolve_contained_rel(rel_path, root, label=label)
    _require(resolved.is_file(), EvidenceMismatchError, f"Missing {label}: {rel_path}")
    _require(
        isinstance(expected_sha, str) and bool(_SHA256_RE.match(expected_sha)),
        EvidenceMismatchError,
        f"Invalid SHA-256 for {label}: {expected_sha!r}",
    )
    actual_sha = _sha256_file(resolved)
    _require(
        actual_sha == expected_sha,
        EvidenceMismatchError,
        f"SHA-256 mismatch for {label}: expected {expected_sha}, got {actual_sha}",
    )
    return resolved.relative_to(root).as_posix(), resolved


def verify_article_claim_crosscheck(
    article_path: Path,
    manifest: Mapping[str, Any] | Path,
    repo_root: Path,
    *,
    residual_tol: float = 1e-11,
) -> CrosscheckGateReport:
    """Verify article hygiene, canonical claim-to-anchor bindings, and pinned evidence/figures.

    Note: ``article_path`` and ``repo_root`` must be ``Path`` instances. Claim ``residual``
    values are self-attested metadata from the manifest author rather than an independent
    numeric re-derivation.
    """
    _require(
        isinstance(repo_root, Path) and repo_root.is_dir(),
        ArticleCrosscheckContractError,
        "repo_root must be an existing directory",
    )
    root = repo_root.resolve()
    tol = validate_tolerance(residual_tol, name="residual_tol")

    art_file = _resolve_contained_path(article_path, root, label="article_path")
    _require(art_file.is_file(), ArticleCrosscheckContractError, f"Missing article: {art_file}")
    try:
        art_bytes = art_file.read_bytes()
        art_text = art_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ArticleCrosscheckContractError(f"Article must be UTF-8: {exc}") from exc
    article_sha256 = hashlib.sha256(art_bytes).hexdigest()

    prose = _strip_frontmatter_and_fences(art_text)
    _require(not _INTERNAL_PANEL_ID_RE.search(prose), ArticleHygieneError, "Leaked th_* panel ID")
    _require(not _PLACEHOLDER_RE.search(prose), ArticleHygieneError, "Unfinished placeholder token")

    data = _load_manifest(manifest, root)
    _require(
        data.get("schema_version") == SCHEMA_VERSION,
        ArticleCrosscheckContractError,
        f"schema_version must be {SCHEMA_VERSION!r}",
    )

    claims_raw, figures_raw = data.get("claims"), data.get("figures")
    if not isinstance(claims_raw, Sequence) or isinstance(claims_raw, (str, bytes)):
        raise ArticleCrosscheckContractError("manifest['claims'] must be a sequence")
    if not isinstance(figures_raw, Sequence) or isinstance(figures_raw, (str, bytes)):
        raise ArticleCrosscheckContractError("manifest['figures'] must be a sequence")

    seen_claims: dict[str, VerifiedClaimRecord] = {}
    max_residual = 0.0
    for idx, entry in enumerate(claims_raw):
        _require(isinstance(entry, Mapping), ArticleCrosscheckContractError, f"Bad claim[{idx}]")
        cid = entry.get("claim_id")
        _require(isinstance(cid, str) and bool(cid), ArticleCrosscheckContractError, "Bad claim_id")
        _require(cid not in seen_claims, EvidenceMismatchError, f"Duplicate claim_id: {cid}")

        expected_anchor = CLAIM_ANCHORS.get(cid)
        _require(
            expected_anchor is not None,
            EvidenceMismatchError,
            f"Unknown claim_id: {cid!r}",
        )

        anchor = entry.get("anchor")
        _require(
            isinstance(anchor, str) and bool(anchor),
            ArticleCrosscheckContractError,
            "Bad anchor",
        )
        _require(
            anchor == expected_anchor,
            EvidenceMismatchError,
            f"Claim {cid!r} anchor mismatch: expected {expected_anchor!r}, got {anchor!r}",
        )
        _require(anchor in prose, EvidenceMismatchError, f"Anchor {anchor!r} missing from prose")

        passed = entry.get("passed")
        _require(type(passed) is bool, ArticleCrosscheckContractError, "passed must be strict bool")
        _require(passed is True, EvidenceMismatchError, f"Claim {cid!r} has passed=False")

        res = validate_tolerance(entry.get("residual"), name=f"claims[{cid}].residual")
        _require(res <= tol, EvidenceMismatchError, f"Claim {cid!r} residual {res} > {tol}")
        max_residual = max(max_residual, res)

        norm_ev, _ = _verify_pinned_file(
            entry.get("evidence_path"), entry.get("sha256"), root, label=f"claims[{cid}]"
        )
        seen_claims[cid] = VerifiedClaimRecord(
            claim_id=cid,
            anchor=anchor,
            evidence_path=norm_ev,
            sha256=str(entry["sha256"]),
            passed=True,
            residual=res,
        )

    missing = REQUIRED_CLAIM_IDS - set(seen_claims)
    _require(not missing, EvidenceMismatchError, f"Missing required claims: {sorted(missing)}")

    verified_figures: set[str] = set()
    for idx, fig in enumerate(figures_raw):
        _require(isinstance(fig, Mapping), ArticleCrosscheckContractError, f"Bad figure[{idx}]")
        norm_fig, _ = _verify_pinned_file(
            fig.get("path"), fig.get("sha256"), root, label=f"figures[{idx}]"
        )
        verified_figures.add(norm_fig)

    for target in _extract_image_targets(prose):
        resolved_fig = _resolve_contained_rel(
            target, root, label=f"image {target!r}", base_dir=art_file.parent, allow_parent=True
        )
        _require(resolved_fig.is_file(), EvidenceMismatchError, f"Missing figure: {target!r}")
        rel_posix = resolved_fig.relative_to(root).as_posix()
        _require(
            rel_posix in verified_figures,
            EvidenceMismatchError,
            f"Unpinned article figure: {rel_posix}",
        )

    report = CrosscheckGateReport(
        ok=True,
        article_sha256=article_sha256,
        checked_claims=tuple(sorted(seen_claims)),
        checked_figures=tuple(sorted(verified_figures)),
        max_residual=max_residual,
        residual_tol=tol,
    )
    _require(
        report.ok is True
        and math.isfinite(report.max_residual)
        and report.max_residual <= report.residual_tol,
        ArticleCrosscheckContractError,
        "Postcondition failed",
    )
    return report
