"""Offline Part I notation checker for The Physics of Golf (#5597)."""

from __future__ import annotations

import argparse
import json
import math
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

CANONICAL_G0_MPS2: Final[float] = 9.80665
PART1_CHAPTER_IDS: Final[tuple[str, ...]] = ("ch03", "ch04", "ch07", "ch08", "ch09", "ch09b")
SCHEMA_VERSION: Final[str] = "affinedrift/notation-symbol-registry/v1"
RESERVED_22: Final[tuple[str, ...]] = (
    "x",
    "f",
    "G",
    "u",
    "M",
    "q",
    "qdot",
    "h",
    "z",
    "p",
    "tau",
    "C",
    "g",
    "B",
    "ad",
    "Ba",
    "W",
    "Uset",
    "eps",
    "J",
    "v",
    "lam",
)
_FORBIDDEN_EXACT: Final[frozenset[str]] = frozenset(
    {"NOTATION.md", "data/agent/symbol_registry.json", "_quarto.yml"}
)
_FORBIDDEN_PREFIXES: Final[tuple[str, ...]] = (
    "research/alpha-war",
    "draft/alpha-war",
    "articles/cf-cp-release-mechanics/",
    "articles/tangent-hyperplanes-series/",
    "pages/upstreamdrift-engine-protocol.qmd",
    "src/affine_control/closed_chain_hand_load",
)
_FORBIDDEN_SUBS: Final[tuple[str, ...]] = (
    "_ch06bbb_forward_modal_shaft.qmd",
    "ch15_shaft_memory.qmd",
)


class Part1ContractError(ValueError):
    """Raised when a Part I notation contract precondition or invariant fails."""


class ForbiddenPathError(Part1ContractError):
    """Raised when an excluded or standing-hold path is targeted."""


@dataclass(frozen=True)
class NotationContract:
    """Validated notation contract metadata."""

    schema_version: str
    reserved_keys: frozenset[str]


@dataclass(frozen=True)
class Part1Finding:
    """Single Part I notation violation with 1-based line number."""

    chapter_id: str
    rel_path: str
    line: int
    rule_id: str
    snippet: str


@dataclass(frozen=True)
class Part1NotationReport:
    """Immutable report returned by ``check_part1_chapters``."""

    checked_chapters: tuple[str, ...]
    passed_count: int
    pass_rate: float
    findings: tuple[Part1Finding, ...]
    passed: bool


@dataclass(frozen=True)
class _RuleSpec:
    rule_id: str
    chapters: tuple[str, ...]
    pattern: re.Pattern[str]


_PART1_RULES: Final[tuple[_RuleSpec, ...]] = (
    _RuleSpec(
        "P1_CH08_C3_COLLISION",
        ("ch08",),
        re.compile(
            r"(?<![A-Za-z_\\])(?:c_\{?[3i]\}?\s*=\s*L_\{?[3i]\}?\s*/\s*2"
            r"|m_\{?[3i]\}?\s*c_\{?[3i]\}?|c_\{?[3i]\}?\s*\^\s*2)"
        ),
    ),
    _RuleSpec(
        "P1_GRAVITY_UPPER_G",
        PART1_CHAPTER_IDS,
        re.compile(r"(?<![A-Za-z_\\])\+\s*G(?:\(q\))?\s*(?:=|\+|-)"),
    ),
    _RuleSpec(
        "P1_GRAVITY_BARE_G_SCALAR",
        PART1_CHAPTER_IDS,
        re.compile(
            r"(?<![A-Za-z_\\])(?:g\s*=\s*9\.8(?:1|0665)?|m\s+g\s*\\sin"
            r"|m\s*(?:\\bm|\\mathbf)\s*\{?g(?!\}?_0)(?![0-9A-Za-z_]))"
        ),
    ),
    _RuleSpec(
        "P1_LEGACY_MASS_COM",
        ("ch03", "ch04"),
        re.compile(r"(?<![A-Za-z_\\])(?:M_\{?[12]\}?|L_\{?[0-9A-Za-z]+,cm\}?)"),
    ),
    _RuleSpec(
        "P1_OVERLOADED_A_JACOBIAN_SCHUR",
        ("ch07", "ch09", "ch09b"),
        re.compile(
            r"(?<![A-Za-z_\\])(?:A(?:\(q\))?\s*\\dot\s*\{?q\}?\s*=\s*0"
            r"|A\s*=\s*J_c\s*M\s*\^\s*\{?-1\}?\s*J_c)"
        ),
    ),
)


def _require(condition: bool, exc_cls: type[Part1ContractError], message: str) -> None:
    """Raise ``exc_cls(message)`` when ``condition`` is false."""
    if not condition:
        raise exc_cls(message)


def _require_finite_real(value: object, name: str) -> float:
    """Return finite float for ``value`` or raise ``Part1ContractError``."""
    _require(
        not isinstance(value, (bool, complex)) and isinstance(value, (int, float)),
        Part1ContractError,
        f"{name} must be a real int or float, got {type(value).__name__}",
    )
    fval = float(value)  # type: ignore[arg-type]
    _require(math.isfinite(fval), Part1ContractError, f"{name} must be finite, got {value!r}")
    return fval


def validate_g0_scalar(value: float, *, atol: float = 1e-3) -> float:
    """Validate scalar gravitational acceleration ``g_0`` against 9.80665 m/s^2."""
    fval, fatol = _require_finite_real(value, "value"), _require_finite_real(atol, "atol")
    _require(fatol > 0.0, Part1ContractError, f"atol must be > 0, got {fatol!r}")
    _require(
        abs(fval - CANONICAL_G0_MPS2) <= fatol,
        Part1ContractError,
        f"g_0 scalar {fval!r} outside {CANONICAL_G0_MPS2} +/- {fatol}",
    )
    return fval


def assert_no_forbidden_paths(paths: Iterable[str]) -> None:
    """Fail closed if any path targets an excluded or standing-hold file."""
    for raw in paths:
        norm = raw.replace("\\", "/").lstrip("./")
        _require(
            not norm.endswith(".qmd")
            and norm not in _FORBIDDEN_EXACT
            and not any(norm.startswith(p) for p in _FORBIDDEN_PREFIXES)
            and not any(sub in norm for sub in _FORBIDDEN_SUBS),
            ForbiddenPathError,
            f"Forbidden or held path: {raw}",
        )


def _read_utf8_inside(path: Path, resolved_root: Path) -> str:
    """Read strict UTF-8 text from ``path`` after verifying it stays inside ``resolved_root``."""
    resolved = path.resolve()
    _require(resolved.is_relative_to(resolved_root), Part1ContractError, f"Escapes root: {path}")
    _require(resolved.is_file(), Part1ContractError, f"Missing required file: {path}")
    try:
        return resolved.read_text(encoding="utf-8", errors="strict")
    except (OSError, UnicodeDecodeError) as exc:
        raise Part1ContractError(f"Failed reading UTF-8 file {path}: {exc}") from exc


def load_notation_contract(repo_root: Path) -> NotationContract:
    """Validate ``NOTATION.md`` and ``data/agent/symbol_registry.json``."""
    _require(repo_root.is_dir(), Part1ContractError, f"repo_root is not a directory: {repo_root}")
    root = repo_root.resolve()
    _read_utf8_inside(root / "NOTATION.md", root)
    raw_reg = _read_utf8_inside(root / "data" / "agent" / "symbol_registry.json", root)
    try:
        payload: object = json.loads(raw_reg)
    except json.JSONDecodeError as exc:
        raise Part1ContractError(f"Invalid JSON in symbol_registry.json: {exc}") from exc
    _require(isinstance(payload, dict), Part1ContractError, "symbol_registry must be an object")
    data = payload if isinstance(payload, dict) else {}
    schema = data.get("schema_version") or data.get("schema")
    _require(schema == SCHEMA_VERSION, Part1ContractError, f"Unexpected schema {schema!r}")
    symbols_raw = data.get("symbols")
    if isinstance(symbols_raw, dict):
        keys = frozenset(str(k) for k in symbols_raw)
        missing = sorted(set(RESERVED_22) - keys)
        _require(not missing, Part1ContractError, f"Missing reserved keys: {missing}")
    elif isinstance(symbols_raw, list):
        keys = frozenset(
            str(i["symbol"]) for i in symbols_raw if isinstance(i, dict) and "symbol" in i
        )
        _require(bool(keys), Part1ContractError, "symbol_registry.json symbols list is empty")
    else:
        raise Part1ContractError("symbol_registry.json 'symbols' must be a dict or list")
    return NotationContract(schema_version=SCHEMA_VERSION, reserved_keys=keys)


def _mask_non_math_blocks(raw_text: str) -> str:
    """Mask YAML frontmatter, fenced code blocks, and opt-out lines preserving line count."""
    out: list[str] = []
    in_fm, fence_ch, fence_n = False, "", 0
    for idx, line in enumerate(raw_text.splitlines(keepends=True)):
        ending = "\n" if line.endswith("\n") else ""
        stripped = line.strip()
        if idx == 0 and stripped == "---":
            in_fm = True
            out.append(ending)
        elif in_fm:
            in_fm = stripped not in ("---", "...")
            out.append(ending)
        elif fence_ch:
            if stripped.startswith(fence_ch * fence_n) and stripped == fence_ch * len(stripped):
                fence_ch, fence_n = "", 0
            out.append(ending)
        elif m := re.match(r"^(`{3,}|~{3,})", stripped):
            fence_ch, fence_n = m.group(1)[0], len(m.group(1))
            out.append(ending)
        elif "<!-- notation-bridge-ok -->" in line:
            out.append(ending)
        else:
            out.append(line)
    masked = "".join(out)
    _require(masked.count("\n") == raw_text.count("\n"), Part1ContractError, "Line-count mismatch")
    return masked


def check_chapter_text(chapter_id: str, rel_path: str, raw_text: str) -> tuple[Part1Finding, ...]:
    """Scan masked chapter text for Part I notation collisions."""
    _require(chapter_id in PART1_CHAPTER_IDS, Part1ContractError, f"Bad chapter {chapter_id!r}")
    masked = _mask_non_math_blocks(raw_text)
    findings = [
        Part1Finding(chapter_id, rel_path, lineno, rule.rule_id, line.strip()[:160])
        for lineno, line in enumerate(masked.splitlines(), start=1)
        for rule in _PART1_RULES
        if chapter_id in rule.chapters and rule.pattern.search(line)
    ]
    findings.sort(key=lambda f: (f.chapter_id, f.line, f.rule_id))
    return tuple(findings)


def check_part1_chapters(repo_root: Path) -> Part1NotationReport:
    """Validate contract and scan all 6 scoped Part I chapters under ``repo_root``."""
    load_notation_contract(repo_root)
    root = repo_root.resolve()
    qdir = root / "articles" / "The_Physics_of_Golf" / "quarto"
    _require(qdir.is_dir(), Part1ContractError, f"Missing quarto directory: {qdir}")
    all_findings: list[Part1Finding] = []
    violated: set[str] = set()
    for cid in PART1_CHAPTER_IDS:
        matches = sorted(qdir.glob(f"{cid}_*.qmd"))
        _require(
            len(matches) == 1, Part1ContractError, f"Expected 1 file for {cid}, got {len(matches)}"
        )
        text = _read_utf8_inside(matches[0], root)
        rel = matches[0].resolve().relative_to(root).as_posix()
        ch_findings = check_chapter_text(cid, rel, text)
        if ch_findings:
            violated.add(cid)
            all_findings.extend(ch_findings)
    all_findings.sort(key=lambda f: (f.chapter_id, f.line, f.rule_id))
    passed_count = len(PART1_CHAPTER_IDS) - len(violated)
    pass_rate = passed_count / float(len(PART1_CHAPTER_IDS))
    _require(
        0 <= passed_count <= 6 and abs(pass_rate - passed_count / 6.0) <= 1e-12,
        Part1ContractError,
        "Part1NotationReport pass_rate invariant violated",
    )
    return Part1NotationReport(
        PART1_CHAPTER_IDS, passed_count, pass_rate, tuple(all_findings), not all_findings
    )


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint returning 0 (clean), 1 (violations), or 2 (contract error)."""
    parser = argparse.ArgumentParser(description="Check PoG Part I notation.")
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    args = parser.parse_args(argv)
    try:
        report = check_part1_chapters(args.repo_root)
    except Part1ContractError:
        return 2
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
