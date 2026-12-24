"""SHA-256-pinned GRF rank-test bundle and ADR-0001 figure provenance gate (Epic #5968).

Contract violations raise ``RankBundleContractError`` (CLI exit 2); provenance drift
raises ``ProvenanceError`` (CLI exit 1). Stdlib + NumPy only, so the file runs as a script.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

BUNDLE_SCHEMA_VERSION = "affinedrift/grf-observability-rank-bundle/v1"
DEFAULT_RCOND = 1e-12
SIGMA_TOLERANCE = 1e-12
EXIT_OK, EXIT_DRIFT, EXIT_CONTRACT = 0, 1, 2

_COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_XMLNS_RE = re.compile(r"""xmlns(?::[\w.-]+)?\s*=\s*["'][^"']*["']""")
_SVG_FORBIDDEN = (
    (re.compile(r"<dc:date\b"), "timestamp <dc:date>"),
    (re.compile(r"data:image/"), "embedded raster data:image/"),
    (re.compile(r"https?://"), "external URL"),
)
_PANEL_ID_RE = re.compile(r"\bth_[0-9a-f]{12}\b")
_NOTATION_LINK_RE = re.compile(r"\]\([^)\s]*NOTATION\.md")
# Every URL form that names a revision: the web views and the raw-content host.
_UD_URL_RE = re.compile(
    r"(https?)://(?:github\.com/D-sorganization/UpstreamDrift/"
    r"(?:blob|tree|raw|blame|commits?)/|raw\.githubusercontent\.com/D-sorganization/UpstreamDrift/)"
    r"([^/\s)#?]+)"
)
_FIGURE_REF_RE = re.compile(r"!\[[^\]]*\]\(([^)\s]+\.svg)")
_BAD_KINDS = {"b": "bool", "c": "complex"}
_PLATES = ("lead", "trail")
_ONE_SIDED_FLAGS = ("fz_nonnegative", "cop_inside", "friction_cone")
_LEAD_3_OF_3 = {"lead_plate_detected": 3, "lead_plate_total": 3}
_FEASIBILITY = {**_LEAD_3_OF_3, "trail_plate_detected": 0, "trail_plate_total": 3}


class RankBundleContractError(ValueError):
    """A precondition on the caller's inputs is violated (CLI exit 2)."""


class ProvenanceError(ValueError):
    """A pinned artifact, rank invariant or article hygiene rule drifted (CLI exit 1)."""


@dataclass(frozen=True)
class RankCaseSpec:
    """One contact map ``G_b`` with its expected rank and nullity."""

    name: str
    matrix: np.ndarray
    expected_rank: int
    expected_nullity: int
    rcond: float = DEFAULT_RCOND


@dataclass(frozen=True)
class ProvenanceReport:
    """Result of a passing provenance check."""

    passed: bool
    schema_version: str
    upstream_commit: str
    checked_inputs: int
    checked_figures: int
    checked_rank_cases: int


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _resolve_inside_root(path: Path, root: Path) -> tuple[Path, str]:
    """Return ``(resolved, posix_rel)``; symlinks and ``..`` are resolved before the test."""
    resolved_root = root.resolve()
    resolved = (resolved_root / path).resolve() if not path.is_absolute() else path.resolve()
    if not resolved.is_relative_to(resolved_root):
        raise RankBundleContractError(f"path escapes repo_root: {path}")
    if not resolved.exists():
        raise RankBundleContractError(f"path does not exist: {path}")
    return resolved, resolved.relative_to(resolved_root).as_posix()


def _require_commit(commit: object, error: type[ValueError]) -> str:
    if not isinstance(commit, str) or not _COMMIT_RE.fullmatch(commit):
        raise error(f"upstream_commit must be a lowercase 40-hex sha, got {commit!r}")
    return commit


def _reject_bad_scalars(matrix: np.ndarray) -> None:
    kinds = {matrix.dtype.kind}
    if matrix.dtype.kind == "O":
        kinds = {np.asarray(item).dtype.kind for item in matrix.flat}
    bad = sorted(_BAD_KINDS[kind] for kind in kinds & _BAD_KINDS.keys())
    if bad:
        raise RankBundleContractError(f"{bad} entries rejected before float64 conversion")


def _require_finite_float64_2d(matrix: object, name: str) -> np.ndarray:
    """Pre-coercion guard: 2-D, non-empty, no bool/complex, finite. Returns a float64 copy."""
    if not isinstance(matrix, np.ndarray):
        raise RankBundleContractError(f"{name}: matrix must be a numpy.ndarray")
    if matrix.ndim != 2 or matrix.size == 0:
        raise RankBundleContractError(f"{name}: matrix must be 2-D and non-empty")
    _reject_bad_scalars(matrix)
    try:
        as_float = np.array(matrix, dtype=np.float64, copy=True)
    except (TypeError, ValueError) as exc:
        raise RankBundleContractError(f"{name}: matrix is not float64-convertible") from exc
    if not np.all(np.isfinite(as_float)):
        raise RankBundleContractError(f"{name}: matrix must be finite (no NaN or inf)")
    return as_float


def _require_rcond(rcond: object, name: str) -> float:
    if isinstance(rcond, bool | np.bool_) or not isinstance(rcond, int | float | np.floating):
        raise RankBundleContractError(f"{name}: rcond must be a real float")
    value = float(rcond)
    if not np.isfinite(value) or value <= 0.0:
        raise RankBundleContractError(f"{name}: rcond must be finite and > 0")
    return value


def _rank_record(name: str, matrix: np.ndarray, rcond: float) -> dict[str, object]:
    sigma = np.linalg.svd(matrix, compute_uv=False)
    sigma_max = float(sigma[0]) if sigma.size else 0.0
    rank = int(np.count_nonzero(sigma > rcond * sigma_max))
    record: dict[str, object] = {"name": name, "matrix": matrix.tolist(), "rcond": rcond}
    record.update(singular_values=sigma.tolist(), sigma_max=sigma_max, computed_rank=rank)
    record["computed_nullity"] = int(matrix.shape[1]) - rank
    return record


def _require_rank_parity(record: dict[str, object], rank: object, nullity: object) -> None:
    if record["computed_rank"] != rank or record["computed_nullity"] != nullity:
        raise ProvenanceError(
            f"{record['name']}: rank/nullity {record['computed_rank']}/"
            f"{record['computed_nullity']} != expected {rank}/{nullity}"
        )


def _case_record(case: RankCaseSpec) -> dict[str, object]:
    matrix = _require_finite_float64_2d(case.matrix, case.name)
    record = _rank_record(case.name, matrix, _require_rcond(case.rcond, case.name))
    _require_rank_parity(record, case.expected_rank, case.expected_nullity)
    record["expected_rank"] = case.expected_rank
    record["expected_nullity"] = case.expected_nullity
    return record


def _scan_svg(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    if "<svg" not in text:
        raise ProvenanceError(f"figure {path.name}: not an svg document")
    scrubbed = _XMLNS_RE.sub("", text)
    for pattern, label in _SVG_FORBIDDEN:
        if pattern.search(scrubbed):
            raise ProvenanceError(f"figure {path.name}: forbidden svg payload ({label})")


def _figure_entries(figures_dir: Path, root: Path) -> list[dict[str, str]]:
    resolved_dir, _ = _resolve_inside_root(figures_dir, root)
    entries = []
    for svg in sorted(resolved_dir.glob("*.svg")):
        resolved, rel = _resolve_inside_root(svg, root)
        _scan_svg(resolved)
        entries.append({"rel_path": rel, "sha256": _sha256(resolved)})
    return entries


def _detector_counts(payload: dict[str, object]) -> dict[str, int]:
    """Count, per plate placement, the residuals whose inferred foot fails a one-sided check.

    Reads the ``detectors`` rows of ``nullspace-counts.json``: one row per
    (residual, plate) pair with three JSON booleans. A summary key is not trusted.
    """
    rows = payload.get("detectors")
    if not isinstance(rows, list) or not rows:
        raise ProvenanceError("nullspace_json detectors must be a non-empty list")
    counts = {f"{plate}_plate_{kind}": 0 for plate in _PLATES for kind in ("detected", "total")}
    seen: set[tuple[object, object]] = set()
    for row in rows:
        fields = row if isinstance(row, dict) else {}
        plate, residual = fields.get("plate_under"), fields.get("residual")
        flags = [fields.get(flag) for flag in _ONE_SIDED_FLAGS]
        well_formed = plate in _PLATES and isinstance(residual, str) and bool(residual.strip())
        if not well_formed or any(type(flag) is not bool for flag in flags):
            raise ProvenanceError(f"detectors row malformed or repeated: {row!r}")
        if (residual, plate) in seen:
            raise ProvenanceError(f"detectors row malformed or repeated: {row!r}")
        seen.add((residual, plate))
        counts[f"{plate}_plate_total"] += 1
        counts[f"{plate}_plate_detected"] += int(not all(flags))
    return counts


def _feasibility(payload: dict[str, object]) -> dict[str, int]:
    """#5972: one-sided feasibility must stay 3/3 lead vs. 0/3 trail."""
    counts = _detector_counts(payload)
    if counts != _FEASIBILITY:
        raise ProvenanceError(f"one_sided_feasibility drifted from 3/3 lead vs 0/3 trail: {counts}")
    return counts


def _verify_feasibility(bundle: dict[str, object], inputs: set[str], root: Path) -> None:
    """Recompute the verdict from every pinned input; the bundle's copy must equal it."""
    if not inputs:
        raise ProvenanceError("bundle inputs must be a non-empty list")
    recorded = bundle.get("one_sided_feasibility")
    for rel in sorted(inputs):
        fresh = _feasibility(_load_json(root / rel, "pinned input"))
        # JSON text comparison: ``True == 1`` and ``3.0 == 3`` must not pass as counts.
        if json.dumps(recorded, sort_keys=True) != json.dumps(fresh, sort_keys=True):
            raise ProvenanceError(
                f"bundle one_sided_feasibility {recorded!r} != recomputed {fresh} from {rel}"
            )


def _load_json(path: Path, what: str) -> dict[str, object]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RankBundleContractError(f"{what} is not readable JSON: {path}") from exc
    if not isinstance(payload, dict):
        raise RankBundleContractError(f"{what} must be a JSON object: {path}")
    return payload


def _is_number_row(value: object) -> bool:
    numbers = (int, float)
    return isinstance(value, list) and all(
        isinstance(item, numbers) and not isinstance(item, bool) for item in value
    )


def _render(value: object, depth: int) -> str:
    """Render the value tree; a list of numbers (or an empty container) stays on one line."""
    if not isinstance(value, Mapping | list) or not value or _is_number_row(value):
        return json.dumps(value, allow_nan=False)
    pad, close = "  " * (depth + 1), "  " * depth
    if isinstance(value, dict):
        body = [
            f"{pad}{json.dumps(key)}: {_render(value[key], depth + 1)}" for key in sorted(value)
        ]
        return "{\n" + ",\n".join(body) + f"\n{close}}}"
    body = [pad + _render(item, depth + 1) for item in value]
    return "[\n" + ",\n".join(body) + f"\n{close}]"


def canonical_text(bundle: Mapping[str, object]) -> str:
    """Sorted, two-space-indented JSON with each row of numbers kept on one line.

    The layout is decided on the value tree, never on serialized text, so a
    string that merely looks like a number row is written verbatim.
    Postcondition: ``json.loads`` of the result equals ``bundle``.
    """
    return _render(bundle, 0) + "\n"


def pinned_upstream_commit(article: Path) -> str:
    """The single 40-hex UpstreamDrift commit every link in ``article`` pins.

    Precondition: the article links UpstreamDrift at exactly one commit, so a
    bundle built from it cannot name a revision the prose does not cite.
    """
    text = article.read_text(encoding="utf-8")
    refs: set[str] = {ref for _, ref in _UD_URL_RE.findall(text)}
    if len(refs) != 1 or not _COMMIT_RE.fullmatch(min(refs)):
        raise RankBundleContractError(
            f"{article.name} must pin exactly one UpstreamDrift commit, found {sorted(refs)}"
        )
    return min(refs)


def build_rank_reproducibility_bundle(
    nullspace_json: Path,
    rank_cases: Sequence[RankCaseSpec],
    figures_dir: Path,
    upstream_commit: str,
    out_path: Path,
    *,
    repo_root: Path,
) -> dict[str, object]:
    """Write canonical JSON to ``out_path`` without mutating inputs (REQ-RB-01/02, ENS-RB-01).

    Paths must sit inside ``repo_root``; the commit is 40-hex; matrices are finite 2-D reals.
    """
    commit = _require_commit(upstream_commit, RankBundleContractError)
    if not rank_cases:
        raise RankBundleContractError("rank_cases must be non-empty")
    input_path, input_rel = _resolve_inside_root(nullspace_json, repo_root)
    bundle = {
        "schema_version": BUNDLE_SCHEMA_VERSION,
        "upstream_commit": commit,
        "inputs": [{"rel_path": input_rel, "sha256": _sha256(input_path)}],
        "one_sided_feasibility": _feasibility(_load_json(input_path, "nullspace_json")),
        "rank_cases": [_case_record(case) for case in rank_cases],
        "figures": _figure_entries(figures_dir, repo_root),
    }
    text = canonical_text(bundle)
    out_path.write_text(text, encoding="utf-8")
    written: dict[str, object] = json.loads(text)
    return written


def _verify_pinned(entries: object, root: Path, kind: str, scan_svg: bool = False) -> set[str]:
    if not isinstance(entries, list):
        raise RankBundleContractError(f"bundle {kind} must be a list")
    seen = set()
    for entry in entries:
        rel, digest = str(entry.get("rel_path", "")), str(entry.get("sha256", ""))
        if ".." in Path(rel).parts or not _SHA256_RE.fullmatch(digest):
            raise ProvenanceError(f"{kind} entry malformed (rel_path/sha256): {entry}")
        try:
            resolved, _ = _resolve_inside_root(Path(rel), root)
        except RankBundleContractError as exc:
            raise ProvenanceError(f"{kind} {rel}: {exc}") from exc
        if _sha256(resolved) != digest:
            raise ProvenanceError(f"{kind} {rel}: sha256 mismatch")
        if scan_svg:
            _scan_svg(resolved)
        seen.add(rel)
    return seen


def _verify_rank_case(record: dict[str, object]) -> None:
    name = str(record.get("name"))
    matrix = _require_finite_float64_2d(np.asarray(record.get("matrix"), dtype=object), name)
    fresh = _rank_record(name, matrix, _require_rcond(record.get("rcond"), name))
    _require_rank_parity(fresh, record.get("computed_rank"), record.get("computed_nullity"))
    _require_rank_parity(fresh, record.get("expected_rank"), record.get("expected_nullity"))
    recorded = np.asarray(record.get("singular_values"), dtype=np.float64)
    computed = np.asarray(fresh["singular_values"], dtype=np.float64)
    if recorded.shape != computed.shape or np.max(np.abs(recorded - computed)) > SIGMA_TOLERANCE:
        raise ProvenanceError(f"{name}: singular values drifted beyond {SIGMA_TOLERANCE}")


def _verify_article(article: Path, root: Path, figure_rels: set[str], commit: str) -> None:
    text = article.read_text(encoding="utf-8")
    if _PANEL_ID_RE.search(text):
        raise ProvenanceError(f"{article.name}: internal panel ID in public prose")
    if _NOTATION_LINK_RE.search(text):
        raise ProvenanceError(f"{article.name}: raw NOTATION.md link")
    links = _UD_URL_RE.findall(text)
    if not links:
        raise ProvenanceError(f"{article.name}: cites no UpstreamDrift commit to pin")
    for scheme, ref in links:
        if scheme != "https" or not _COMMIT_RE.fullmatch(ref):
            raise ProvenanceError(f"{article.name}: unpinned UpstreamDrift URL (ref {ref!r})")
        if ref != commit:
            raise ProvenanceError(
                f"{article.name}: cited commit {ref} differs from the bundle's upstream_commit"
            )
    pinned = {(root / rel).resolve() for rel in figure_rels}
    for target in _FIGURE_REF_RE.findall(text):
        if (article.parent / target).resolve() not in pinned:
            raise ProvenanceError(f"{article.name}: figure {target} missing from manifest")


def verify_rank_bundle_provenance(
    bundle_path: Path, *, repo_root: Path, article_qmd: Path
) -> ProvenanceReport:
    """Read-only provenance check (INV-5968-RB-01..03); returns a frozen passing report."""
    if not bundle_path.is_file():
        raise RankBundleContractError(f"bundle not found: {bundle_path}")
    article, _ = _resolve_inside_root(article_qmd, repo_root)
    bundle = _load_json(bundle_path, "bundle")
    if bundle.get("schema_version") != BUNDLE_SCHEMA_VERSION:
        raise ProvenanceError(f"unexpected schema_version {bundle.get('schema_version')!r}")
    commit = _require_commit(bundle.get("upstream_commit"), ProvenanceError)
    inputs = _verify_pinned(bundle.get("inputs"), repo_root, "input")
    _verify_feasibility(bundle, inputs, repo_root)
    figures = _verify_pinned(bundle.get("figures"), repo_root, "figure", scan_svg=True)
    cases = bundle.get("rank_cases")
    if not isinstance(cases, list) or not cases:
        raise ProvenanceError("bundle rank_cases must be a non-empty list")
    for record in cases:
        _verify_rank_case(record)
    _verify_article(article, repo_root, figures, commit)
    counts = (len(inputs), len(figures), len(cases))
    return ProvenanceReport(True, BUNDLE_SCHEMA_VERSION, commit, *counts)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI: ``--check`` exits 0 on a clean match, 1 on drift, 2 on contract errors."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", required=True)
    for flag in ("--bundle", "--repo-root", "--article"):
        parser.add_argument(flag, type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = verify_rank_bundle_provenance(
            args.bundle, repo_root=args.repo_root, article_qmd=args.article
        )
    except (ProvenanceError, RankBundleContractError) as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return EXIT_DRIFT if isinstance(exc, ProvenanceError) else EXIT_CONTRACT
    print(f"ok: {report.checked_rank_cases} rank cases, {report.checked_figures} figures")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
