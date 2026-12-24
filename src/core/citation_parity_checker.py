"""Canonical equation, constant, and symbol citation parity checker."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections.abc import Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from enum import IntEnum
from pathlib import Path
from typing import Any

import yaml

MAX_DEPTH = 16
MAX_NODES = 100_000
_SHA40_RE = re.compile(r"[0-9a-fA-F]{40}")
_ANCHOR_RE = re.compile(r"^(.+)@([^/\s]+)/(.+?)(?:#L(\d+)-L(\d+))?$")
_DEAD = frozenset(
    {
        "MISSING_UPSTREAM_ANCHOR",
        "DEAD_UPSTREAM_ANCHOR",
        "FLOATING_UPSTREAM_REF",
        "UPSTREAM_SHA_MISMATCH",
        "INVALID_LINE_RANGE",
        "LOCAL_REF_MISSING",
    }
)


class ParityExitCode(IntEnum):
    CLEAN = 0
    VALUE_OR_SYMBOL_DRIFT = 10
    DEAD_CITATION_LINK = 11
    MISSING_OR_EMPTY_CORPUS = 12
    PARSE_OR_CONTRACT_ERROR = 13


class CitationParityContractError(ValueError):
    def __init__(self, exit_code: ParityExitCode, code: str, message: str) -> None:
        """Initialize the contract error with its typed exit code."""
        super().__init__(message)
        self.exit_code, self.code, self.message = exit_code, code, message


def require_contract(cond: bool, exit_code: ParityExitCode, code: str, msg: str) -> None:
    """Raise a typed contract error when the condition is false."""
    if not cond:
        raise CitationParityContractError(exit_code, code, msg)


def _err(code: str, msg: str) -> CitationParityContractError:
    """Build a parse/contract error with the given code."""
    return CitationParityContractError(ParityExitCode.PARSE_OR_CONTRACT_ERROR, code, msg)


def _req(cond: bool, code: str, msg: str) -> None:
    """Raise a parse/contract error when the condition is false."""
    require_contract(cond, ParityExitCode.PARSE_OR_CONTRACT_ERROR, code, msg)


def _guard_acyclic(obj: Any, max_depth: int = MAX_DEPTH, max_nodes: int = MAX_NODES) -> None:
    """Iteratively reject reference cycles, over-deep containers and fan-out past the budget."""
    stack: list[tuple[Any, int, frozenset[int]]] = [(obj, 0, frozenset())]
    visited = 0
    while stack:
        node, depth, ancestors = stack.pop()
        visited += 1
        if visited > max_nodes:
            raise _err("CONTAINER_NODE_BUDGET_EXCEEDED", "container exceeds the node budget")
        if depth > max_depth:
            raise _err("CYCLIC_OR_DEEP_CONTAINER", "container exceeds maximum depth")
        container = isinstance(node, (Mapping, AbstractSet)) or (
            isinstance(node, Sequence) and not isinstance(node, (str, bytes))
        )
        if not container:
            continue
        if id(node) in ancestors:
            raise _err("CYCLIC_OR_DEEP_CONTAINER", "container contains a reference cycle")
        seen = ancestors | {id(node)}
        children = (
            [x for pair in node.items() for x in pair] if isinstance(node, Mapping) else list(node)
        )
        stack.extend((child, depth + 1, seen) for child in children)


def _as_finite_float(val: Any, field: str) -> float:
    """Return a finite float, rejecting bool, NaN, Inf and out-of-range magnitudes."""
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise _err("NON_FINITE_OR_BOOL_NUMERIC", f"{field} must be a finite number")
    try:
        number = float(val)
    except OverflowError as exc:
        # YAML preserves arbitrary-precision integers, so float() can overflow.
        raise _err("NON_FINITE_OR_BOOL_NUMERIC", f"{field} exceeds the finite range") from exc
    if not math.isfinite(number):
        raise _err("NON_FINITE_OR_BOOL_NUMERIC", f"{field} must be a finite number")
    return number + 0.0


def _as_tolerance(val: Any, field: str) -> float:
    """Return a tolerance constrained to [0.0, 1.0]."""
    tol = _as_finite_float(val, field)
    _req(0.0 <= tol <= 1.0, "INVALID_TOLERANCE", f"{field} must lie within [0.0, 1.0]")
    return tol + 0.0


class _StrictLoader(yaml.SafeLoader):
    def construct_mapping(self, node: Any, deep: bool = False) -> Any:
        """Construct a mapping, rejecting duplicate keys."""
        seen: set[Any] = set()
        for key_node, _ in node.value:
            if isinstance(key_node, yaml.ScalarNode):
                if key_node.value in seen:
                    raise _err("DUPLICATE_SYMBOL_KEY", "duplicate YAML key")
                seen.add(key_node.value)
        return super().construct_mapping(node, deep=deep)


def load_yaml_strict(text: Any) -> Any:
    """Parse YAML text, rejecting duplicate keys."""
    _req(isinstance(text, str), "INVALID_YAML_TEXT", "YAML input must be text")
    try:
        # Reader.__init__ scans for non-printable characters before get_single_data(),
        # so constructing the loader raises ReaderError outside the parse call itself.
        loader = _StrictLoader(text)
        return loader.get_single_data()
    except CitationParityContractError:
        raise
    except (yaml.YAMLError, ValueError, TypeError, RecursionError) as exc:
        raise _err("MALFORMED_YAML", "YAML failed to parse") from exc


def _read_text(path: Path) -> str:
    """Read a UTF-8 target, mapping decode/read failures to typed exit 13."""
    try:
        return path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise _err("UNREADABLE_TARGET", "target file is not readable UTF-8 text") from exc


def _no_citations(msg: str) -> CitationParityContractError:
    """Build a missing/empty-corpus error for files without citations."""
    return CitationParityContractError(
        ParityExitCode.MISSING_OR_EMPTY_CORPUS, "NO_READABLE_CITATIONS", msg
    )


@dataclass(frozen=True)
class ParityViolation:
    file_path: str
    symbol: str
    rule_code: str
    message: str = ""


@dataclass(frozen=True)
class ParityReport:
    exit_code: ParityExitCode
    checked_files: int
    checked_citations: int
    violations: tuple[ParityViolation, ...] = ()


def _is_pinned_anchor(match: re.Match[str], repo: str) -> bool:
    """Return whether a parsed anchor names `repo` at a 40-hex commit."""
    return match.group(1) == repo and _SHA40_RE.fullmatch(match.group(2)) is not None


def _anchor_sha_differs(match: re.Match[str], sha: str) -> bool:
    """Return whether a parsed anchor names a commit other than the registry pin."""
    return match.group(2).lower() != sha.lower()


def _anchor_range_inverted(match: re.Match[str]) -> bool:
    """Return whether a parsed anchor carries a line range that ends before it starts."""
    start, end = match.group(4), match.group(5)
    return start is not None and end is not None and _digit_str_gt(start, end)


def _require_source_anchor(anchor: Any, name: str, repo: str, sha: str) -> None:
    """Require a symbol anchor to name `repo` at the registry pin over a forward range."""
    match = _ANCHOR_RE.match(anchor) if isinstance(anchor, str) and anchor else None
    if match is None or not _is_pinned_anchor(match, repo):
        raise _err(
            "INVALID_SOURCE_ANCHOR", f"{name}.source_anchor must pin {repo} at a 40-hex commit"
        )
    _req(
        not _anchor_sha_differs(match, sha),
        "UPSTREAM_SHA_MISMATCH",
        f"{name}.source_anchor SHA differs from the registry upstream_sha",
    )
    _req(
        not _anchor_range_inverted(match),
        "INVALID_LINE_RANGE",
        f"{name}.source_anchor line range is inverted",
    )


def _require_provenance(definition: Mapping[str, Any], name: str, repo: str, sha: str) -> None:
    """Require a pinned source anchor or an explicit provenance note for one symbol."""
    anchor = definition.get("source_anchor")
    note = definition.get("provenance")
    if anchor is not None:
        _require_source_anchor(anchor, name, repo, sha)
    if note is not None:
        _req(
            isinstance(note, str) and bool(note.strip()),
            "INVALID_PROVENANCE",
            f"{name}.provenance must be non-empty text",
        )
    _req(
        anchor is not None or note is not None,
        "MISSING_SYMBOL_PROVENANCE",
        f"{name} records no source_anchor or provenance",
    )


def _normalize(
    canonical: Any, *, require_provenance: bool = False
) -> tuple[str, str, dict[str, dict[str, Any]]]:
    """Validate and normalize the canonical registry."""
    _req(isinstance(canonical, Mapping), "INVALID_CANONICAL_REGISTRY", "registry must be a mapping")
    _guard_acyclic(canonical)
    _req("symbols" in canonical, "MISSING_SYMBOLS", "registry must define symbols")
    sha = canonical.get("upstream_sha")
    _req(sha is not None, "MISSING_UPSTREAM_PIN", "registry must pin upstream_sha")
    _req(
        isinstance(sha, str) and bool(_SHA40_RE.fullmatch(sha)),
        "INVALID_UPSTREAM_SHA",
        "bad SHA pin",
    )
    repo = str(canonical.get("upstream_repo", "D-sorganization/UpstreamDrift"))
    raw = canonical["symbols"]
    if isinstance(raw, Mapping):
        items = [(str(k), v) for k, v in raw.items()]
    elif isinstance(raw, Sequence) and not isinstance(raw, (str, bytes)):
        items = []
        for entry in raw:
            _req(
                isinstance(entry, Mapping) and "symbol" in entry,
                "INVALID_SYMBOL_DEFINITION",
                "bad symbol",
            )
            items.append((str(entry["symbol"]), entry))
    else:
        raise _err("INVALID_SYMBOL_DEFINITION", "symbols must be a mapping or list")
    symbols: dict[str, dict[str, Any]] = {}
    for name, definition in items:
        _req(name not in symbols, "DUPLICATE_SYMBOL_KEY", f"duplicate symbol {name}")
        _req(
            isinstance(definition, Mapping),
            "INVALID_SYMBOL_DEFINITION",
            "definition must be a mapping",
        )
        symbols[name] = {
            "equation_id": (
                str(definition["equation_id"]) if definition.get("equation_id") else None
            ),
            "value": (
                _as_finite_float(definition["value"], f"{name}.value")
                if "value" in definition
                else None
            ),
            "unit": str(definition["unit"]) if definition.get("unit") else None,
            "tol": _as_tolerance(definition["tol"], f"{name}.tol") if "tol" in definition else 0.0,
        }
        if require_provenance:
            _require_provenance(definition, name, repo, sha)
    return repo, str(sha), symbols


def load_canonical_registry(path: Path) -> dict[str, Any]:
    """Load and validate a canonical registry file."""
    require_contract(
        isinstance(path, Path) and path.is_file(),
        ParityExitCode.MISSING_OR_EMPTY_CORPUS,
        "MISSING_TARGET_FILE",
        "registry file is missing",
    )
    parsed = load_yaml_strict(_read_text(path))
    _normalize(parsed, require_provenance=True)
    return dict(parsed)


def _citations(text: str) -> list[Any]:
    """Return citations parsed from Markdown frontmatter, failing closed if none."""
    cleaned = text.removeprefix("\ufeff")
    lines = cleaned.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if not lines or lines[0].rstrip() != "---":
        raise _no_citations("file has no readable frontmatter citations")
    closing = next((i for i in range(1, len(lines)) if lines[i].rstrip() == "---"), None)
    _req(closing is not None, "MALFORMED_FRONTMATTER", "frontmatter lacks a closing delimiter")
    parsed = load_yaml_strict("\n".join(lines[1:closing]))
    if parsed is None:
        raise _no_citations("file has no readable frontmatter citations")
    _req(isinstance(parsed, Mapping), "MALFORMED_FRONTMATTER", "frontmatter root must be a mapping")
    _guard_acyclic(parsed)
    if "citations" not in parsed:
        raise _no_citations("file has no readable frontmatter citations")
    citations = parsed.get("citations", [])
    _req(
        isinstance(citations, Sequence) and not isinstance(citations, (str, bytes)),
        "INVALID_CITATIONS",
        "citations must be a list",
    )
    if len(citations) == 0:
        raise _no_citations("file has no readable frontmatter citations")
    return list(citations)


def _local_dead(local_ref: Any, root: Path) -> bool:
    """Return whether a local reference is missing or escapes the root."""
    if not isinstance(local_ref, str) or not local_ref or Path(local_ref).is_absolute():
        return True
    try:
        target = (root / local_ref).resolve()
        target.relative_to(root)
        return not target.is_file()
    except (ValueError, OSError):
        return True


def _digit_str_gt(left: str, right: str) -> bool:
    """Compare digit strings by magnitude without int() digit limits."""
    a_str = left.lstrip("0") or "0"
    b_str = right.lstrip("0") or "0"
    return (len(a_str), a_str) > (len(b_str), b_str)


def _link_violations(
    entry: Any, repo: str, sha: str, root: Path, rel: str, symbol: str
) -> list[ParityViolation]:
    """Return violations for upstream anchors and local references."""
    out: list[ParityViolation] = []

    def add(rule: str, msg: str) -> None:
        """Append a violation for this citation."""
        out.append(ParityViolation(rel, symbol, rule, msg))

    anchor = entry.get("upstream_anchor")
    if anchor is None:
        add("MISSING_UPSTREAM_ANCHOR", "citation lacks upstream_anchor")
    elif not isinstance(anchor, str) or not anchor:
        add("DEAD_UPSTREAM_ANCHOR", "upstream_anchor must be text")
    else:
        match = _ANCHOR_RE.match(anchor)
        if match is None:
            add("FLOATING_UPSTREAM_REF", "anchor lacks a 40-hex pin")
        else:
            if not _is_pinned_anchor(match, repo):
                add("FLOATING_UPSTREAM_REF", "anchor lacks a 40-hex pin")
            elif _anchor_sha_differs(match, sha):
                add("UPSTREAM_SHA_MISMATCH", "anchor SHA differs from pin")
            if _anchor_range_inverted(match):
                add("INVALID_LINE_RANGE", "anchor line range is inverted")
    local_ref = entry.get("local_ref")
    if local_ref is not None and _local_dead(local_ref, root):
        add("LOCAL_REF_MISSING", "local_ref target does not exist under repo root")
    return out


def _citation_violations(
    entry: Any, symbols: dict[str, dict[str, Any]], repo: str, sha: str, root: Path, rel: str
) -> list[ParityViolation]:
    """Return all parity violations for one citation."""
    _req(
        isinstance(entry, Mapping)
        and isinstance(entry.get("symbol"), str)
        and bool(entry.get("symbol")),
        "MALFORMED_CITATION",
        "citation must be a mapping with a symbol",
    )
    symbol = str(entry["symbol"])
    out = _link_violations(entry, repo, sha, root, rel, symbol)

    def add(rule: str, msg: str) -> None:
        """Append a violation for this citation."""
        out.append(ParityViolation(rel, symbol, rule, msg))

    definition = symbols.get(symbol)
    if definition is None:
        add("UNDEFINED_SYMBOL", "symbol not in registry")
        return out
    if (
        entry.get("equation_id") is not None
        and str(entry["equation_id"]) != definition["equation_id"]
    ):
        add("EQUATION_ID_DRIFT", "equation_id differs from canonical")
    if entry.get("unit") is not None and str(entry["unit"]) != definition["unit"]:
        add("UNIT_DRIFT", "unit differs from canonical")
    if "tol" in entry:
        cited_tol = _as_tolerance(entry["tol"], f"{symbol}.tol")
    else:
        cited_tol = None
    if "value" in entry:
        cited = _as_finite_float(entry["value"], f"{symbol}.value")
        if definition["value"] is None:
            add("MISSING_CANONICAL_VALUE", "cited value has no canonical value to recompute")
        else:
            tol = definition["tol"] if cited_tol is None else min(definition["tol"], cited_tol)
            if abs(cited - definition["value"]) > tol:
                add("CONSTANT_VALUE_DRIFT", "value differs beyond tolerance")
    return out


def check_corpus_parity(
    canonical: Mapping[str, Any], corpus_paths: Sequence[Path], repo_root: Path
) -> ParityReport:
    """Check corpus citations against the canonical registry."""
    repo, sha, symbols = _normalize(canonical)
    corpus_err = ParityExitCode.MISSING_OR_EMPTY_CORPUS
    require_contract(
        isinstance(repo_root, Path) and repo_root.is_dir(),
        corpus_err,
        "INVALID_REPO_ROOT",
        "repo_root must be an existing directory",
    )
    require_contract(
        isinstance(corpus_paths, Sequence)
        and not isinstance(corpus_paths, (str, bytes, Path))
        and len(corpus_paths) > 0,
        corpus_err,
        "EMPTY_CORPUS",
        "corpus must be non-empty",
    )
    root = repo_root.resolve()
    violations: list[ParityViolation] = []
    checked = 0
    for path in corpus_paths:
        require_contract(
            isinstance(path, Path), corpus_err, "INVALID_CORPUS_PATH", "paths must be Path"
        )
        resolved = path.resolve()
        try:
            rel = resolved.relative_to(root).as_posix()
        except ValueError as exc:
            raise CitationParityContractError(
                corpus_err, "PATH_ESCAPES_REPO_ROOT", "path escapes root"
            ) from exc
        require_contract(
            resolved.is_file(), corpus_err, "MISSING_TARGET_FILE", "target file is missing"
        )
        for entry in _citations(_read_text(resolved)):
            checked += 1
            violations.extend(_citation_violations(entry, symbols, repo, sha, root, rel))
    require_contract(
        checked > 0, corpus_err, "NO_READABLE_CITATIONS", "corpus has no readable citations"
    )
    ordered = tuple(sorted(violations, key=lambda v: (v.file_path, v.symbol, v.rule_code)))
    if any(v.rule_code in _DEAD for v in ordered):
        code = ParityExitCode.DEAD_CITATION_LINK
    elif ordered:
        code = ParityExitCode.VALUE_OR_SYMBOL_DRIFT
    else:
        code = ParityExitCode.CLEAN
    return ParityReport(code, len(corpus_paths), checked, ordered)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the parity CLI and return its typed exit code."""
    parser = argparse.ArgumentParser(
        description="Check citation parity against a canonical registry."
    )
    parser.add_argument("--registry", required=True, type=Path)
    parser.add_argument("--repo-root", required=True, type=Path)
    parser.add_argument("paths", nargs="+", type=Path)
    args = parser.parse_args(argv)
    try:
        report = check_corpus_parity(
            load_canonical_registry(args.registry), list(args.paths), args.repo_root
        )
        payload: dict[str, Any] = {
            "checked_citations": report.checked_citations,
            "checked_files": report.checked_files,
            "exit_code": int(report.exit_code),
            "violations": [
                {
                    "file_path": v.file_path,
                    "message": v.message,
                    "rule_code": v.rule_code,
                    "symbol": v.symbol,
                }
                for v in report.violations
            ],
        }
        code = int(report.exit_code)
    except CitationParityContractError as exc:
        payload, code = {
            "code": exc.code,
            "error": exc.message,
            "exit_code": int(exc.exit_code),
        }, int(exc.exit_code)
    sys.stdout.write(json.dumps(payload, allow_nan=False, sort_keys=True) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
