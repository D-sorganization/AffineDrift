"""Intra-chapter eta collision guard for The Physics of Golf (Refs #5597, pog-b F6).

NOTATION.md:862 registers ``\\eta`` for viscosity and efficiency (energy), while Ch. 11/22
use ``\\eta`` solely as a modal/elastic coordinate and Ch. 13 uses ``\\eta_b, \\eta_{\\rm loss}``
solely for impact energy fractions. Ch. 14 (web and print) overloads ``\\eta`` for both in one
chapter under a signed claim-audit review; this guard scans all 68 PoG sources, byte-pins those
2 files, verifies collision physics, and rejects forged reports.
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
MAX_SOURCES, SHA256_HEX_LEN, FRACTION_RTOL, ENERGY_SUM_ATOL = 10_000, 64, 1e-4, 1e-12
EXIT_OK, EXIT_DRIFT, EXIT_CONTRACT_ERROR = 0, 1, 2
RESERVATIONS: Final[tuple[tuple[str, str], ...]] = (
    ("η", "Viscosity, efficiency"),
    ("eta", "Fluids, energy"),
)
_FM_DELIM, _FENCE_OPEN = re.compile(r"^(?:---|\.\.\.)$"), re.compile(r"^(`{3,}|~{3,})")
_CHAPTER_ID, _HEX = re.compile(r"^(ch\d+[a-z]?)(?:_|$)"), frozenset("0123456789abcdef")
_FIX: Final[str] = r"separate modal eta (e.g. q_s) from impact fractions (f_b, f_c, f_D)"
_LOGGER = logging.getLogger(__name__)
_MODAL_PAT: Final[str] = (
    r"(?:r_h\s*\(\s*\\eta\s*\)|\\partial\s*\\eta(?![a-zA-Z])"
    r"|\\dot\s*\{?\s*\\eta\s*\}?(?![a-zA-Z])|\\ddot\s*\{?\s*\\eta\s*\}?(?![a-zA-Z])"
    r"|k(?:_s)?\s*\\eta(?:\s*\^\s*2)?(?![a-zA-Z_])|\\eta\s*=\s*A\s*\\cos)"
)
_FRACTION_PAT: Final[str] = (
    r"\\eta\s*_\s*(?:(?:b|c|D)(?![A-Za-z0-9_])"
    r"|\{\s*(?:b|c|D|\\(?:rm|mathrm)\s*\{?\s*loss\s*\}?)\s*\})"
)
MODAL_RULE: Final[op.GlyphRule] = op.GlyphRule(
    "pog-eta-modal-in-collision-chapter", re.compile(_MODAL_PAT), "modal eta collision", _FIX
)
FRACTION_RULE: Final[op.GlyphRule] = op.GlyphRule(
    "pog-eta-energy-fraction-collision", re.compile(_FRACTION_PAT), "energy-fraction eta", _FIX
)
RULES: Final[tuple[op.GlyphRule, ...]] = (MODAL_RULE, FRACTION_RULE)
_ALL_RULES: Final[frozenset[str]] = frozenset(r.rule_id for r in RULES)


def _require(condition: bool, message: str) -> None:
    """Raise ``NotationContractError`` when ``condition`` is false."""
    if not condition:
        raise NotationContractError(message)


def _sort_key(finding: NotationFinding) -> tuple[str, int, str]:
    """Return deterministic (path, line, rule_id) ordering key."""
    return finding.path, finding.line, finding.rule_id


def _require_real(
    value: object, name: str, *, allow_zero: bool = False, allow_negative: bool = False
) -> float:
    """Validate a non-bool finite real scalar against optional sign bounds."""
    ok = not isinstance(value, (bool, complex)) and isinstance(value, (int, float))
    _require(ok, f"{name} must be a non-bool real scalar")
    num = float(value)  # type: ignore[arg-type]
    _require(math.isfinite(num), f"{name} must be finite, got {value!r}")
    if not allow_negative:
        _require(num >= 0.0 if allow_zero else num > 0.0, f"{name} out of range: {num!r}")
    return num


def compute_collision_energy_fractions(
    club_mass_kg: float, ball_mass_kg: float, cor: float
) -> tuple[float, float, float]:
    """Compute 1D central-impact energy fractions (eta_b, eta_c, eta_D) in [0, 1]."""
    m_club = _require_real(club_mass_kg, "club_mass_kg")
    m_ball = _require_real(ball_mass_kg, "ball_mass_kg")
    restitution = _require_real(cor, "cor", allow_zero=True)
    _require(restitution <= 1.0, f"cor must lie in [0, 1], got {restitution!r}")
    total = m_club + m_ball
    eta_b = (m_ball * m_club * (1.0 + restitution) ** 2) / (total**2)
    eta_c = ((m_club - restitution * m_ball) / total) ** 2
    eta_d = (m_ball / total) * (1.0 - restitution**2)
    _require(abs((eta_b + eta_c + eta_d) - 1.0) <= ENERGY_SUM_ATOL, "energy partition drift")
    return eta_b, eta_c, eta_d


def verify_collision_energy_fractions(
    club_mass_kg: float, ball_mass_kg: float, cor: float, reported: Sequence[float]
) -> tuple[float, float, float]:
    """Recompute collision energy fractions and verify reported values within FRACTION_RTOL."""
    expected = compute_collision_energy_fractions(club_mass_kg, ball_mass_kg, cor)
    _require(len(reported) == len(expected), "reported energy fractions must have length 3")
    for label, exp, raw in zip(("eta_b", "eta_c", "eta_D"), expected, reported, strict=True):
        rep = _require_real(raw, label, allow_zero=True)
        rel = abs(rep - exp) / max(exp, math.ulp(1.0))
        _require(rel <= FRACTION_RTOL, f"{label} relative error {rel:.3e} exceeds {FRACTION_RTOL}")
    return expected


def compute_modal_elastic_power(
    stiffness_n_per_m: float, displacement_m: float, velocity_m_per_s: float
) -> float:
    """Compute undamped modal elastic power P_e = -k_s * eta * eta_dot in watts."""
    stiffness = _require_real(stiffness_n_per_m, "stiffness_n_per_m")
    disp = _require_real(displacement_m, "displacement_m", allow_zero=True, allow_negative=True)
    vel = _require_real(velocity_m_per_s, "velocity_m_per_s", allow_zero=True, allow_negative=True)
    return -stiffness * disp * vel


@dataclass(frozen=True)
class DeferredPin:
    """Claim-audit-bound source whose intra-chapter eta collision awaits re-review."""

    path: str
    sha256: str
    occurrences: int
    rules: frozenset[str]
    reason: str = op.DEFERRAL_REASON

    def __post_init__(self) -> None:
        """Validate pin metadata, SHA-256 hex digest, occurrence count, and rule membership."""
        _require(isinstance(self.path, str) and bool(self.path.strip()), "pin path required")
        hex_ok = len(self.sha256) == SHA256_HEX_LEN and set(self.sha256) <= _HEX
        _require(isinstance(self.sha256, str) and hex_ok, "pin sha256 must be 64 lowercase hex")
        int_ok = not isinstance(self.occurrences, bool) and isinstance(self.occurrences, int)
        _require(int_ok and self.occurrences >= 1, f"bad pin occurrences: {self.occurrences!r}")
        _require(bool(self.rules) and self.rules <= _ALL_RULES, "unknown pin rules")


_CH14_HITS: Final[int] = 13
_PIN_DIGESTS: Final[tuple[tuple[str, str, int, frozenset[str]], ...]] = (
    (
        f"{QUARTO_DIR}/ch14_complete_swing.qmd",
        "c4cf29f809549e2545940a56bd4bb694610e62d7c94455efbae0cdc749c03391",
        _CH14_HITS,
        _ALL_RULES,
    ),
    (
        f"{CHAPTERS_DIR}/ch14_complete_swing.tex",
        "0ff438c3ac3cbdcb9aee6cdad001a5d1e54af381d0eb30fcafba7ef73ac9dbec",
        _CH14_HITS,
        _ALL_RULES,
    ),
)
DEFERRED_SOURCES: Final[tuple[DeferredPin, ...]] = tuple(DeferredPin(*row) for row in _PIN_DIGESTS)


@dataclass(frozen=True)
class Ch14EtaReport:
    """Immutable verdict whose ``passed`` flag is derived, never caller-supplied."""

    findings: tuple[NotationFinding, ...]
    deferred: tuple[NotationFinding, ...]

    def __post_init__(self) -> None:
        """Reject non-tuple, unsorted, or undeclared deferred entries."""
        declared = {(pin.path, rid) for pin in DEFERRED_SOURCES for rid in pin.rules}
        for name, items in (("findings", self.findings), ("deferred", self.deferred)):
            _require(isinstance(items, tuple), f"Ch14EtaReport {name} must be a tuple")
            _require(all(isinstance(i, NotationFinding) for i in items), f"bad {name} item")
            _require([_sort_key(i) for i in items] == sorted(_sort_key(i) for i in items), "sorted")
        for item in self.deferred:
            _require((item.path, item.rule_id) in declared, f"undeclared deferral {item.rule_id}")

    @property
    def passed(self) -> bool:
        """True iff zero unresolved findings exist."""
        return not self.findings


def rule_ids() -> tuple[str, ...]:
    """Return every rule id in declaration order."""
    return tuple(rule.rule_id for rule in RULES)


def _mask_lines(text: str) -> list[str]:
    """Blank YAML frontmatter and fenced code while preserving 1-based line numbers."""
    kept, in_fm, fence_run = [], False, ""
    for idx, line in enumerate(text.splitlines()):
        stripped = line.strip()
        if idx == 0 and stripped == "---":
            in_fm = True
        elif in_fm:
            in_fm = not _FM_DELIM.match(stripped)
        elif fence_run:
            fence_run = (
                ""
                if stripped.startswith(fence_run) and stripped == fence_run[0] * len(stripped)
                else fence_run
            )
        elif fence := _FENCE_OPEN.match(stripped):
            fence_run = fence.group(1)
        else:
            kept.append(line)
            continue
        kept.append("")
    return kept


def verify_notation_md_contract(path: Path | None = None, *, raw_text: str | None = None) -> None:
    """Fail unless NOTATION.md still registers eta for viscosity and efficiency."""
    if raw_text is None:
        if path is None or not path.is_file():
            raise NotationContractError(f"missing reservation source: {path}")
        try:
            raw_text = path.read_text(encoding="utf-8", errors="strict")
        except (OSError, UnicodeDecodeError) as exc:
            raise NotationContractError(f"unreadable NOTATION.md: {exc}") from exc
    missing = [lbl for glyph, lbl in RESERVATIONS if glyph not in raw_text or lbl not in raw_text]
    _require(not missing, "NOTATION.md no longer declares " + ", ".join(missing))


def _line_findings(
    chapter_name: str, masked: Sequence[str], rule: op.GlyphRule
) -> list[NotationFinding]:
    """Collect findings for one rule over pre-masked lines."""
    return [
        NotationFinding(
            chapter_name,
            no,
            rule.rule_id,
            line.strip()[: op.SNIPPET_CHARS],
            f"{rule.message}; {rule.fix}",
        )
        for no, line in enumerate(masked, start=1)
        if rule.pattern.search(line)
    ]


def audit_chapter_text(chapter_name: str, text: object) -> tuple[NotationFinding, ...]:
    """Return every intra-chapter eta collision finding in one Physics of Golf source."""
    _require(isinstance(chapter_name, str), "chapter_name must be str")
    _require(not any(h in chapter_name for h in HOLDS), f"standing hold refused: {chapter_name}")
    _require(_CHAPTER_ID.match(Path(chapter_name).stem) is not None, f"bad chapter: {chapter_name}")
    if not isinstance(text, str) or not text.strip():
        raise NotationContractError(f"chapter text for {chapter_name} must be a non-empty str")
    masked = _mask_lines(text)
    modal_hits = _line_findings(chapter_name, masked, MODAL_RULE)
    fraction_hits = _line_findings(chapter_name, masked, FRACTION_RULE)
    if not (modal_hits and fraction_hits):
        return ()
    return tuple(sorted([*modal_hits, *fraction_hits], key=_sort_key))


def _pin_result(
    pin: DeferredPin | None, digest: str, hits: Sequence[NotationFinding]
) -> tuple[list[NotationFinding], list[NotationFinding]]:
    """Classify findings for one file against its optional byte-pinned deferral."""
    if pin is None:
        return list(hits), []
    if digest == pin.sha256 and len(hits) == pin.occurrences:
        return [], list(hits)
    if not hits:
        return [], []
    msg = f"pinned deferral of {pin.occurrences} eta collision hit(s) expired ({len(hits)})"
    return [NotationFinding(pin.path, 0, "pog-deferral-expired", pin.reason, msg), *hits], []


def _iter_sources(root: Path, floor: int) -> Iterator[tuple[str, str, str]]:
    """Yield (relative_posix, utf8_text, sha256) for every judged PoG source."""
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
        rel = path.relative_to(root).as_posix()
        try:
            raw = path.read_bytes()
            body = raw.decode("utf-8", errors="strict")
        except (OSError, UnicodeDecodeError) as exc:
            raise NotationContractError(f"unreadable source {rel}: {exc}") from exc
        yield rel, body, hashlib.sha256(raw).hexdigest()


def audit_repo_slice(repo_root: Path, *, min_sources: object = MIN_SOURCES) -> Ch14EtaReport:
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
    return Ch14EtaReport(
        tuple(sorted(findings, key=_sort_key)), tuple(sorted(deferred, key=_sort_key))
    )


def verify_report_matches_repo(
    report: Ch14EtaReport, repo_root: Path, *, min_sources: object = MIN_SOURCES
) -> Ch14EtaReport:
    """Recompute the repository verdict and refuse any forged or stale report."""
    _require(isinstance(report, Ch14EtaReport), "report must be a Ch14EtaReport")
    recomputed = audit_repo_slice(repo_root, min_sources=min_sources)
    _require(report == recomputed, "supplied report does not match recomputed repository verdict")
    return recomputed


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point: 0 clean, 1 unresolved drift, 2 contract error."""
    parser = argparse.ArgumentParser(description="Audit PoG intra-chapter eta collision usage.")
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument("--min-sources", type=int, default=MIN_SOURCES)
    args = parser.parse_args(argv)
    try:
        report = audit_repo_slice(args.repo_root, min_sources=args.min_sources)
    except (NotationContractError, OSError) as exc:
        _LOGGER.error("PoG eta collision guard cannot run: %s", exc)
        return EXIT_CONTRACT_ERROR
    for f in report.findings:
        _LOGGER.warning("%s:%d [%s] %s", f.path, f.line, f.rule_id, f.message)
    _LOGGER.info("eta guard: %d findings, %d deferrals", len(report.findings), len(report.deferred))
    return EXIT_OK if report.passed else EXIT_DRIFT


if __name__ == "__main__":
    raise SystemExit(main())
