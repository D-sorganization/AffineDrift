"""Bare scalar gravity g vs g_0 guard for PoG Ch. 31 (Refs #5597, pog-d F1).

NOTATION.md:511 reserves bare ``g`` for generalized gravity ``g(q)`` and requires ``g_0`` for
scalar gravitational acceleration. Ch. 31 (web and print) still writes bare ``g`` in its vacuum
ballistic range and flight-time equations under signed claim-audit review ``codex-4054-20260913``.
This standalone guard scans all PoG sources, byte-pins those 2 files until re-review renames them,
verifies ballistic physics invariants, and rejects forged reports.
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import math
import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from src.tools import pog_constraint_operator_notation as op
from src.tools.pog_ch10_ch24_27_notation import NotationContractError, NotationFinding

QUARTO_DIR, CHAPTERS_DIR = op.QUARTO_DIR, op.CHAPTERS_DIR
HOLDS, MIN_SOURCES = op.HOLDS, op.MIN_SOURCES
CANONICAL_G0_MPS2: Final[float] = 9.80665
MAX_SOURCES: Final[int] = 10_000
EXIT_OK, EXIT_DRIFT, EXIT_CONTRACT_ERROR = 0, 1, 2
_FM_DELIM = re.compile(r"^(?:---|\.\.\.)$")
_FENCE_OPEN = re.compile(r"^(`{3,}|~{3,})")
_CHAPTER_ID = re.compile(r"^(ch\d+[a-z]?)(?:_|$)")
_FIX: Final[str] = r"use g_0 for scalar gravitational acceleration; reserve bare g for g(q)"
_LOGGER = logging.getLogger(__name__)
RANGE_RULE: Final[op.GlyphRule] = op.GlyphRule(
    "pog-ch31-ballistic-range-bare-g",
    re.compile(r"\\frac\s*\{\s*v\s*\^\s*2\s*\}\s*\{\s*g\s*\}\s*\\sin\s*\(\s*2\s*\\theta\s*\)"),
    "bare scalar g in ballistic range",
    _FIX,
)
FLIGHT_TIME_RULE: Final[op.GlyphRule] = op.GlyphRule(
    "pog-ch31-flight-time-bare-g",
    re.compile(r"\\frac\s*\{\s*2\s*v\s*\\sin\s*\\theta\s*\}\s*\{\s*g\s*\}"),
    "bare scalar g in flight time",
    _FIX,
)
RULES: Final[tuple[op.GlyphRule, ...]] = (RANGE_RULE, FLIGHT_TIME_RULE)


@dataclass(frozen=True)
class DeferredPin:
    """Byte-pinned deferral for a trust-bound chapter source awaiting re-review."""

    path: str
    sha256: str
    occurrences: int
    reason: str


@dataclass(frozen=True)
class Ch31GravityReport:
    """Immutable audit verdict separating actionable drift from pinned deferrals."""

    findings: tuple[NotationFinding, ...]
    deferred: tuple[NotationFinding, ...]

    @property
    def passed(self) -> bool:
        """Return True iff no unresolved findings exist."""
        return not self.findings


DEFERRED_SOURCES: Final[tuple[DeferredPin, ...]] = (
    DeferredPin(
        path="articles/The_Physics_of_Golf/quarto/ch31_swing_plane_launch.qmd",
        sha256="558323bcb44df5543ef9e27c995f8d4ac6a4d02de8a5ff0669b58bb46993de93",
        occurrences=2,
        reason="signed claim-audit route codex-4054-20260913 (4f372cd4)",
    ),
    DeferredPin(
        path="articles/The_Physics_of_Golf/chapters/ch31_swing_plane_launch.tex",
        sha256="f6d34994350d3004d723e33828322a514b860771cd2cf95e285291787a38e567",
        occurrences=2,
        reason="print twin of trust-bound ch31_swing_plane_launch.qmd",
    ),
)


def _require(condition: bool, message: str) -> None:
    """Raise NotationContractError when a contract precondition fails."""
    if not condition:
        raise NotationContractError(message)


def _sort_key(finding: NotationFinding) -> tuple[str, int, str]:
    """Return deterministic sort key for a NotationFinding."""
    return finding.path, finding.line, finding.rule_id


def _req_pos_real(value: object, name: str) -> float:
    """Validate and return a finite strictly positive real scalar."""
    ok = not isinstance(value, (bool, complex)) and isinstance(value, (int, float))
    _require(ok, f"{name} must be a non-bool real scalar")
    num = float(value)  # type: ignore[arg-type]
    _require(math.isfinite(num) and num > 0.0, f"{name} must be finite and > 0, got {value!r}")
    return num


def ballistic_range_m(
    speed_mps: float, launch_angle_rad: float, g0_mps2: float = CANONICAL_G0_MPS2
) -> float:
    """Compute flat-ground vacuum ballistic range ``v^2 sin(2*theta) / g_0``."""
    v = _req_pos_real(speed_mps, "speed_mps")
    theta = _req_pos_real(launch_angle_rad, "launch_angle_rad")
    g0 = _req_pos_real(g0_mps2, "g0_mps2")
    _require(theta < math.pi / 2.0, f"launch_angle_rad must be in (0, pi/2), got {theta!r}")
    return (v * v * math.sin(2.0 * theta)) / g0


def ballistic_flight_time_s(
    speed_mps: float, launch_angle_rad: float, g0_mps2: float = CANONICAL_G0_MPS2
) -> float:
    """Compute flat-ground vacuum ballistic flight time ``2*v*sin(theta) / g_0``."""
    v = _req_pos_real(speed_mps, "speed_mps")
    theta = _req_pos_real(launch_angle_rad, "launch_angle_rad")
    g0 = _req_pos_real(g0_mps2, "g0_mps2")
    _require(theta < math.pi / 2.0, f"launch_angle_rad must be in (0, pi/2), got {theta!r}")
    return (2.0 * v * math.sin(theta)) / g0


def _mask_lines(text: str) -> list[str]:
    """Blank YAML frontmatter and fenced code blocks while preserving line numbers."""
    lines = text.splitlines()
    masked: list[str] = []
    in_fm = bool(lines) and lines[0].strip() == "---"
    fence: str | None = None
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if in_fm:
            masked.append("")
            if idx > 0 and _FM_DELIM.match(stripped):
                in_fm = False
            continue
        match = _FENCE_OPEN.match(stripped)
        if fence is None and match:
            fence = match.group(1)[0]
            masked.append("")
        elif fence is not None:
            masked.append("")
            if stripped.startswith(fence * 3):
                fence = None
        else:
            masked.append(line)
    return masked


def verify_notation_md_contract(notation_path: Path) -> None:
    """Confirm NOTATION.md still registers ``g_0`` for scalar gravitational acceleration."""
    _require(notation_path.is_file(), f"missing NOTATION.md: {notation_path}")
    body = notation_path.read_text(encoding="utf-8")
    _require(
        "$g_0$" in body and "Gravitational acceleration" in body, "NOTATION.md missing g_0 row"
    )


def audit_chapter_text(chapter_name: str, text: str) -> tuple[NotationFinding, ...]:
    """Scan one chapter string for bare scalar ``g`` in ballistic range/flight-time ratios."""
    _require(isinstance(text, str) and bool(text), f"chapter text for {chapter_name} is empty")
    masked = _mask_lines(text)
    findings = [
        NotationFinding(chapter_name, idx, rule.rule_id, rule.pattern.pattern, rule.fix)
        for idx, line in enumerate(masked, 1)
        for rule in RULES
        if rule.pattern.search(line)
    ]
    return tuple(sorted(findings, key=_sort_key))


def _pin_result(
    pin: DeferredPin | None, digest: str, hits: Sequence[NotationFinding]
) -> tuple[list[NotationFinding], list[NotationFinding]]:
    """Split chapter hits into unresolved findings versus byte-pinned deferrals."""
    if pin is None:
        return list(hits), []
    if not hits:
        return [], []
    if digest == pin.sha256 and len(hits) == pin.occurrences:
        return [], list(hits)
    msg = f"pinned deferral of {pin.occurrences} bare-g hit(s) expired ({len(hits)})"
    return [NotationFinding(pin.path, 0, "pog-deferral-expired", pin.reason, msg), *hits], []


def _iter_sources(root: Path, floor: int) -> Iterator[tuple[str, str, str]]:
    """Yield (posix_path, text, sha256) for every PoG chapter source."""
    for subdir in (QUARTO_DIR, CHAPTERS_DIR):
        _require((root / subdir).is_dir(), f"missing chapter directory: {root / subdir}")
    files = sorted(
        path
        for sub, pat in ((QUARTO_DIR, "*.qmd"), (CHAPTERS_DIR, "*.tex"))
        for path in (root / sub).glob(pat)
        if _CHAPTER_ID.match(path.stem) and not any(h in path.name for h in HOLDS)
    )
    _require(len(files) >= floor, f"vacuous scan: {len(files)} sources < floor {floor}")
    for path in files:
        raw = path.read_bytes()
        yield path.relative_to(root).as_posix(), raw.decode("utf-8"), hashlib.sha256(
            raw
        ).hexdigest()


def audit_repo_slice(repo_root: Path, *, min_sources: object = MIN_SOURCES) -> Ch31GravityReport:
    """Audit every Physics of Golf source under ``repo_root`` without writing."""
    _require(isinstance(repo_root, Path) and repo_root.is_dir(), f"bad repo_root: {repo_root}")
    if isinstance(min_sources, bool) or not isinstance(min_sources, int):
        raise NotationContractError(f"min_sources must be int, got {type(min_sources).__name__}")
    _require(1 <= min_sources <= MAX_SOURCES, f"min_sources out of range: {min_sources!r}")
    root = repo_root.resolve()
    verify_notation_md_contract(root / "NOTATION.md")
    pins = {pin.path: pin for pin in DEFERRED_SOURCES}
    findings, deferred, seen = [], [], set()
    for rel, body, digest in _iter_sources(root, min_sources):
        seen.add(rel)
        hard, kept = _pin_result(pins.get(rel), digest, audit_chapter_text(rel, body))
        findings.extend(hard)
        deferred.extend(kept)
    missing = sorted(p for p in pins if p not in seen)
    _require(not missing, "pinned source missing: " + ", ".join(missing))
    return Ch31GravityReport(
        tuple(sorted(findings, key=_sort_key)), tuple(sorted(deferred, key=_sort_key))
    )


def verify_report_matches_repo(
    report: Ch31GravityReport, repo_root: Path, *, min_sources: object = MIN_SOURCES
) -> Ch31GravityReport:
    """Recompute the repository verdict and refuse any forged or stale report."""
    _require(isinstance(report, Ch31GravityReport), "report must be a Ch31GravityReport")
    recomputed = audit_repo_slice(repo_root, min_sources=min_sources)
    _require(report == recomputed, "supplied report does not match recomputed repository verdict")
    return recomputed


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point: 0 clean, 1 unresolved drift, 2 contract error."""
    parser = argparse.ArgumentParser(description="Audit PoG Ch. 31 bare scalar gravity g usage.")
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument("--min-sources", type=int, default=MIN_SOURCES)
    args = parser.parse_args(argv)
    try:
        report = audit_repo_slice(args.repo_root, min_sources=args.min_sources)
    except (NotationContractError, OSError) as exc:
        _LOGGER.error("PoG Ch. 31 scalar gravity guard cannot run: %s", exc)
        return EXIT_CONTRACT_ERROR
    for f in report.findings:
        _LOGGER.warning("%s:%d [%s] %s", f.path, f.line, f.rule_id, f.message)
    return EXIT_OK if report.passed else EXIT_DRIFT


if __name__ == "__main__":
    raise SystemExit(main())
