"""Offline Part I notation checker for The Physics of Golf (#5597)."""

from __future__ import annotations

import argparse
import json
import math
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

CANONICAL_G0_MPS2: Final[float] = 9.80665
DEFAULT_G0_RTOL: Final[float] = 1e-4
PART1_CHAPTER_IDS: Final[tuple[str, ...]] = ("ch03", "ch04", "ch07", "ch08", "ch09", "ch09b")
PART1_CORE_SYMBOLS: Final[frozenset[str]] = frozenset({"g", "G", "M", "J", "c", "h"})
SCHEMA_VERSION: Final[str] = "affinedrift/notation-symbol-registry/v1"
_C3_SUB: Final[str] = r"c_(?:[3i](?![0-9A-Za-z])|\{[3i]\})"
_L3_SUB: Final[str] = r"L_(?:[3i](?![0-9A-Za-z])|\{[3i]\})"
_M3_SUB: Final[str] = r"m_(?:[3i](?![0-9A-Za-z])|\{[3i]\})"
RESERVED_22: Final[tuple[str, ...]] = tuple(
    "x f G u M q qdot h z p tau C g B ad Ba W Uset eps J v lam".split()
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

    def __post_init__(self) -> None:
        """Enforce recomputed verdict invariants on construction."""
        _recompute_and_check_verdict(_report_as_mapping(self))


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
            rf"(?<![A-Za-z_\\])(?:{_C3_SUB}\s*=\s*{_L3_SUB}\s*/\s*2"
            rf"|{_M3_SUB}\s*{_C3_SUB}|{_C3_SUB}\s*\^\s*2)"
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
        re.compile(
            r"(?<![A-Za-z_\\])(?:M_(?:[12](?![0-9A-Za-z])|\{[12]\})"
            r"|L_(?:\{[0-9A-Za-z]+,\s*(?:\\(?:text|mathrm)\{cm\}|cm)\}"
            r"|[0-9A-Za-z]+,cm(?![0-9A-Za-z])))"
        ),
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


def validate_g0_scalar(value: float, *, rtol: float = DEFAULT_G0_RTOL) -> float:
    """Validate scalar gravitational acceleration ``g_0`` using relative tolerance."""
    fval, frtol = _require_finite_real(value, "value"), _require_finite_real(rtol, "rtol")
    _require(0.0 < frtol < 1.0, Part1ContractError, f"rtol must be in (0, 1), got {frtol!r}")
    rel_err = abs(fval - CANONICAL_G0_MPS2) / CANONICAL_G0_MPS2
    _require(
        rel_err <= frtol,
        Part1ContractError,
        f"g_0 scalar {fval!r} relative error {rel_err:.6g} exceeds rtol {frtol!r}",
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


def _parse_symbol_keys(symbols_raw: object) -> frozenset[str]:
    """Validate and extract symbol keys from dict or list registry payloads."""
    if isinstance(symbols_raw, dict):
        keys = frozenset(str(k) for k in symbols_raw)
        missing = sorted(set(RESERVED_22) - keys)
        _require(not missing, Part1ContractError, f"Missing reserved keys: {missing}")
        return keys
    if isinstance(symbols_raw, list):
        seen: list[str] = []
        for item in symbols_raw:
            _require(
                isinstance(item, dict) and isinstance(item.get("symbol"), str) and item["symbol"],
                Part1ContractError,
                "symbol_registry.json list entries must be dicts with non-empty 'symbol'",
            )
            seen.append(str(item["symbol"]))
        keys = frozenset(seen)
        _require(len(keys) == len(seen), Part1ContractError, "Duplicate symbols in registry")
        missing_core = sorted(PART1_CORE_SYMBOLS - keys)
        _require(not missing_core, Part1ContractError, f"Missing core symbols: {missing_core}")
        return keys
    raise Part1ContractError("symbol_registry.json 'symbols' must be a dict or list")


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
    keys = _parse_symbol_keys(data.get("symbols"))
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


def _require_int(value: object, name: str) -> int:
    """Return non-bool ``int`` for ``value`` or raise ``Part1ContractError``."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise Part1ContractError(f"{name} must be int, got {value!r}")
    return value


def _report_as_mapping(report: Part1NotationReport) -> dict[str, object]:
    """Serialize ``Part1NotationReport`` fields into a mapping for verification."""
    return {
        "checked_chapters": report.checked_chapters,
        "passed_count": report.passed_count,
        "pass_rate": report.pass_rate,
        "findings": report.findings,
        "passed": report.passed,
    }


def _coerce_finding(item: object) -> Part1Finding:
    """Validate and normalize one finding entry from a report record."""
    if isinstance(item, Part1Finding):
        finding = item
    elif isinstance(item, Mapping):
        line_val = _require_int(item.get("line"), "finding.line")
        finding = Part1Finding(
            str(item.get("chapter_id", "")),
            str(item.get("rel_path", "")),
            line_val,
            str(item.get("rule_id", "")),
            str(item.get("snippet", "")),
        )
    else:
        raise Part1ContractError(f"Unsupported finding entry: {type(item).__name__}")
    line_int = _require_int(finding.line, "finding.line")
    _require(
        finding.chapter_id in PART1_CHAPTER_IDS and line_int >= 1 and bool(finding.rule_id),
        Part1ContractError,
        f"Invalid finding metadata: {finding!r}",
    )
    return finding


def _recompute_and_check_verdict(
    record: Mapping[str, object],
) -> tuple[tuple[Part1Finding, ...], int, float, bool]:
    """Recompute verdict from record inputs and reject forged verdict fields."""
    checked = record.get("checked_chapters")
    _require(
        isinstance(checked, (tuple, list)) and tuple(checked) == PART1_CHAPTER_IDS,
        Part1ContractError,
        f"checked_chapters must equal {PART1_CHAPTER_IDS!r}",
    )
    raw_findings = record.get("findings")
    if not isinstance(raw_findings, (tuple, list)):
        raise Part1ContractError("findings must be seq")
    norm_findings = tuple(_coerce_finding(item) for item in raw_findings)
    passed_count = _require_int(record.get("passed_count"), "passed_count")
    fpass_rate = _require_finite_real(record.get("pass_rate"), "pass_rate")
    passed = record.get("passed")
    _require(isinstance(passed, bool), Part1ContractError, f"passed must be bool, got {passed!r}")
    violated = {finding.chapter_id for finding in norm_findings}
    expected_count = len(PART1_CHAPTER_IDS) - len(violated)
    expected_rate = expected_count / float(len(PART1_CHAPTER_IDS))
    expected_passed = not norm_findings
    _require(
        passed_count == expected_count
        and math.isclose(fpass_rate, expected_rate, rel_tol=1e-12, abs_tol=0.0)
        and passed is expected_passed,
        Part1ContractError,
        "Part1NotationReport verdict disagrees with recomputed inputs",
    )
    return norm_findings, expected_count, expected_rate, expected_passed


def verify_part1_report(report: Part1NotationReport | Mapping[str, object]) -> Part1NotationReport:
    """Recompute verdict from inputs and return a verified ``Part1NotationReport``."""
    if isinstance(report, Part1NotationReport):
        _recompute_and_check_verdict(_report_as_mapping(report))
        return report
    _require(isinstance(report, Mapping), Part1ContractError, "report must be a report or mapping")
    findings, passed_count, pass_rate, passed = _recompute_and_check_verdict(report)
    return Part1NotationReport(PART1_CHAPTER_IDS, passed_count, pass_rate, findings, passed)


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
    report = Part1NotationReport(
        PART1_CHAPTER_IDS, passed_count, pass_rate, tuple(all_findings), not all_findings
    )
    return verify_part1_report(report)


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
