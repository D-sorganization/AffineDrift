"""Joint-to-absolute angle-map A collision guard for The Physics of Golf (Refs #5597, pog-a F8).

NOTATION.md:513 flags overloaded ``A`` across Part I while Ch. 3 (web and print) writes ``A`` for
the angle map alongside state Jacobian ``A(t)=f_x`` under a signed claim-audit review. This guard
scans all 68 PoG sources, byte-pins Ch. 3, checks virtual-work invariants, and rejects forgeries.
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
MAX_SOURCES, SHA256_HEX_LEN, ACCOUNT_RTOL = 10_000, 64, 5e-4
POWER_ATOL, ENERGY_ATOL, DET_ATOL = 1e-10, 1e-10, 1e-12
EXIT_OK, EXIT_DRIFT, EXIT_CONTRACT_ERROR = 0, 1, 2
RESERVATIONS: Final[tuple[tuple[str, str], ...]] = (
    ("$J_c$", "Not $A$"),
    ("$M(q)$", "Generalized inertia matrix"),
    ("$\\tau$", "Applied generalized force or torque"),
)
_FM_DELIM, _FENCE_OPEN = re.compile(r"^(?:---|\.\.\.)$"), re.compile(r"^(`{3,}|~{3,})")
_CHAPTER_ID, _HEX = re.compile(r"^(ch\d+[a-z]?)(?:_|$)"), frozenset("0123456789abcdef")
_FIX: Final[str] = r"use T_q or J_\alpha for the angle map; reserve A(t)=f_x for state Jacobians"
_LOGGER = logging.getLogger(__name__)
_B = r"(?:\\(?:bm|mathbf|boldsymbol)\s*)"
_S = r"(?:_\s*(?:[A-Za-z0-9]|\\[A-Za-z]+|\{(?:[^{}]|\{[^{}]*\})*\}))?"
_A = rf"(?:{_B}\{{\s*A{_S}\s*\}}|{_B}A{_S}|(?<![A-Za-z\\])A{_S}){_S}"
_IT = r"\^\s*\{?\s*-\s*(?:\\(?:mathsf|mathrm|text)\s*\{\s*T\s*\}|T|\\top)\s*\}?"
_I1 = r"\^\s*\{?\s*-\s*1\s*\}?"
_R_DEF = (
    rf"(?:(?:{_B}\{{?\s*)?\\alpha\s*\}}?\s*=\s*{_A}\s*(?:{_B}\{{?\s*)?q(?![A-Za-z0-9_])"
    rf"|{_A}\s*=\s*\\begin\{{[bpv]matrix\}}\s*1\s*&\s*0\s*\\\\\s*1\s*&\s*1\s*\\end\{{[bpv]matrix\}})"
)
_R_F = rf"(?:(?:{_B}\{{?\s*)?Q_\s*\{{?\\alpha\}}?\s*\}}?\s*=\s*)?{_A}\s*{_IT}\s*(?:{_B}\{{?\s*)?\\tau(?![A-Za-z])"
_R_M = rf"(?:(?:{_B}\{{?\s*)?M_\s*\{{?\\alpha\}}?\s*\}}?\s*=\s*)?{_A}\s*{_IT}\s*(?:{_B}\{{?\s*)?M(?:_\s*\{{?q\}}?)?\s*\}}?\s*{_A}\s*{_I1}"
RULES: Final[tuple[op.GlyphRule, ...]] = (
    op.GlyphRule("pog-ch03-angle-map-a-def", re.compile(_R_DEF), "angle-map A definition", _FIX),
    op.GlyphRule("pog-ch03-angle-map-a-force", re.compile(_R_F), "virtual-work A^-T tau", _FIX),
    op.GlyphRule(
        "pog-ch03-angle-map-a-mass", re.compile(_R_M), "mass congruence A^-T M A^-1", _FIX
    ),
)
ANGLE_MAP_DEF_RULE, ANGLE_MAP_FORCE_RULE, ANGLE_MAP_MASS_RULE = RULES
_ALL_RULES: Final[frozenset[str]] = frozenset(r.rule_id for r in RULES)


def _require(condition: bool, message: str) -> None:
    """Raise ``NotationContractError`` when ``condition`` is false."""
    if not condition:
        raise NotationContractError(message)


def _sort_key(finding: NotationFinding) -> tuple[str, int, str]:
    """Return deterministic (path, line, rule_id) ordering key."""
    return finding.path, finding.line, finding.rule_id


def _require_real(value: object, name: str) -> float:
    """Validate a non-bool finite real scalar."""
    if isinstance(value, (bool, complex)) or not isinstance(value, (int, float)):
        raise NotationContractError(f"{name} must be a non-bool real scalar")
    num = float(value)
    _require(math.isfinite(num), f"{name} must be finite, got {value!r}")
    return num


def _require_vec(values: object, name: str, length: int) -> tuple[float, ...]:
    """Validate a fixed-length tuple of finite non-bool real scalars."""
    if not isinstance(values, tuple) or len(values) != length:
        raise NotationContractError(f"{name} must be {length}-tuple")
    items: tuple[object, ...] = values
    return tuple(_require_real(v, f"{name}[{i}]") for i, v in enumerate(items))


@dataclass(frozen=True)
class TwoLinkTransformInputs:
    """Validated two-link relative-coordinate mass matrix (m11, m12, m22), velocity, and torque."""

    m_q: tuple[float, float, float]
    qdot: tuple[float, float]
    tau: tuple[float, float]

    def __post_init__(self) -> None:
        """Enforce finite real tuples and symmetric positive-definite M_q."""
        m11, m12, m22 = _require_vec(self.m_q, "m_q", 3)
        _require(m11 > 0.0 and m22 > 0.0, f"m_q diagonals out of range: {(m11, m22)!r}")
        _require(m11 * m22 - m12 * m12 > 0.0, "M_q must be SPD (det > 0)")
        _require_vec(self.qdot, "qdot", 2)
        _require_vec(self.tau, "tau", 2)


@dataclass(frozen=True)
class CoordinateTransformAccount:
    """Absolute-angle velocity, force, mass congruence, energy, power, and Schur inertia."""

    alpha_dot: tuple[float, float]
    q_alpha: tuple[float, float]
    m_alpha: tuple[float, float, float]
    kinetic_energy_j: float
    power_w: float
    schur_inertia: float


def compute_coordinate_transform(params: TwoLinkTransformInputs) -> CoordinateTransformAccount:
    """Apply T_q=[[1,0],[1,1]] virtual-work and congruence transforms and verify invariants."""
    _require(isinstance(params, TwoLinkTransformInputs), "params must be TwoLinkTransformInputs")
    m11, m12, m22 = (float(x) for x in params.m_q)
    qd1, qd2, t1, t2 = (float(x) for x in (*params.qdot, *params.tau))
    ad1, ad2, qa1, qa2 = qd1, qd1 + qd2, t1 - t2, t2
    ma11, ma12, ma22 = m11 - 2.0 * m12 + m22, m12 - m22, m22
    _require(ma11 > 0.0 and abs((ma11 * ma22 - ma12**2) - (m11 * m22 - m12**2)) <= DET_ATOL, "SPD")
    ke_q = 0.5 * (m11 * qd1**2 + 2.0 * m12 * qd1 * qd2 + m22 * qd2**2)
    ke_a = 0.5 * (ma11 * ad1**2 + 2.0 * ma12 * ad1 * ad2 + ma22 * ad2**2)
    _require(abs(ke_a - ke_q) <= ENERGY_ATOL, "kinetic energy invariance drift")
    p_q = t1 * qd1 + t2 * qd2
    _require(abs((qa1 * ad1 + qa2 * ad2) - p_q) <= POWER_ATOL, "virtual-work power drift")
    schur = m11 - (m12**2) / m22
    return CoordinateTransformAccount((ad1, ad2), (qa1, qa2), (ma11, ma12, ma22), ke_q, p_q, schur)


def verify_coordinate_transform(
    params: TwoLinkTransformInputs, reported: Sequence[float]
) -> CoordinateTransformAccount:
    """Verify Ch. 3's reported (kinetic_energy_j, power_w, schur_inertia) within ACCOUNT_RTOL."""
    acct = compute_coordinate_transform(params)
    expected = (acct.kinetic_energy_j, acct.power_w, acct.schur_inertia)
    labels = ("kinetic_energy_j", "power_w", "schur_inertia")
    _require(len(reported) == len(labels), "reported transform account must have length 3")
    for label, exp, raw in zip(labels, expected, reported, strict=True):
        rep = _require_real(raw, label)
        rel = abs(rep - exp) / max(abs(exp), math.ulp(1.0))
        _require(rel <= ACCOUNT_RTOL, f"{label} relative error {rel:.3e} exceeds {ACCOUNT_RTOL}")
    return acct


@dataclass(frozen=True)
class DeferredPin:
    """Claim-audit-bound source whose Ch. 3 angle-map A awaits re-review."""

    path: str
    sha256: str
    occurrences: int
    rules: frozenset[str]
    reason: str = op.DEFERRAL_REASON

    def __post_init__(self) -> None:
        """Validate pin metadata, SHA-256 hex digest, occurrence count, and rule membership."""
        hex_ok = len(self.sha256) == SHA256_HEX_LEN and set(self.sha256) <= _HEX
        int_ok = not isinstance(self.occurrences, bool) and isinstance(self.occurrences, int)
        _require(isinstance(self.path, str) and bool(self.path.strip()), "pin path required")
        _require(isinstance(self.sha256, str) and hex_ok, "pin sha256 must be 64 lowercase hex")
        _require(int_ok and self.occurrences >= 1, f"bad pin occurrences: {self.occurrences!r}")
        _require(bool(self.rules) and self.rules <= _ALL_RULES, "unknown pin rules")


_QMD_SHA = "f5d8134c877cc35852c30389c3f8806fec93b3cd40056961a36356952e3f9735"
_TEX_SHA = "58401be594fdec3cbe57b35308c408ea3b6ab082072d62cd389e92c35a6f494d"
DEFERRED_SOURCES: Final[tuple[DeferredPin, ...]] = (
    DeferredPin(f"{QUARTO_DIR}/ch03_double_pendulum.qmd", _QMD_SHA, 3, _ALL_RULES),
    DeferredPin(f"{CHAPTERS_DIR}/ch03_double_pendulum.tex", _TEX_SHA, 3, _ALL_RULES),
)


@dataclass(frozen=True)
class Ch03AngleMapReport:
    """Immutable verdict whose ``passed`` flag is derived, never caller-supplied."""

    findings: tuple[NotationFinding, ...]
    deferred: tuple[NotationFinding, ...]

    def __post_init__(self) -> None:
        """Reject non-tuple, unsorted, or undeclared deferred entries."""
        declared = {(pin.path, rid) for pin in DEFERRED_SOURCES for rid in pin.rules}
        for name, items in (("findings", self.findings), ("deferred", self.deferred)):
            ok = isinstance(items, tuple) and all(isinstance(i, NotationFinding) for i in items)
            _require(ok, f"Ch03AngleMapReport {name} must be a tuple of NotationFinding")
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
    kept, in_fm, fence = [], False, ""
    for idx, line in enumerate(text.splitlines()):
        s = line.strip()
        if idx == 0 and s == "---":
            in_fm = True
        elif in_fm:
            in_fm = not _FM_DELIM.match(s)
        elif fence:
            fence = "" if s.startswith(fence) and s == fence[0] * len(s) else fence
        elif m := _FENCE_OPEN.match(s):
            fence = m.group(1)
        else:
            kept.append(line)
            continue
        kept.append("")
    return kept


def verify_notation_md_contract(path: Path | None = None, *, raw_text: str | None = None) -> None:
    """Fail unless NOTATION.md still anchors the Part I A-avoidance and M/tau rows."""
    if raw_text is None:
        if path is None or not path.is_file():
            raise NotationContractError(f"missing reservation source: {path}")
        try:
            raw_text = path.read_text(encoding="utf-8", errors="strict")
        except (OSError, UnicodeDecodeError) as exc:
            raise NotationContractError(f"unreadable NOTATION.md: {exc}") from exc
    missing = [lbl for glyph, lbl in RESERVATIONS if glyph not in raw_text or lbl not in raw_text]
    _require(not missing, "NOTATION.md no longer declares " + ", ".join(missing))


def audit_chapter_text(chapter_name: str, text: object) -> tuple[NotationFinding, ...]:
    """Return every joint-to-absolute angle-map A collision finding in one PoG source."""
    _require(isinstance(chapter_name, str), "chapter_name must be str")
    _require(not any(h in chapter_name for h in HOLDS), f"standing hold refused: {chapter_name}")
    _require(_CHAPTER_ID.match(Path(chapter_name).stem) is not None, f"bad chapter: {chapter_name}")
    if not isinstance(text, str) or not text.strip():
        raise NotationContractError(f"chapter text for {chapter_name} must be a non-empty str")
    lines = _mask_lines(text)
    lim = op.SNIPPET_CHARS
    hits = [
        NotationFinding(chapter_name, no, r.rule_id, ln.strip()[:lim], r.message)
        for r in RULES
        for no, ln in enumerate(lines, start=1)
        if r.pattern.search(ln)
    ]
    return tuple(sorted(hits, key=_sort_key))


def _pin_result(
    pin: DeferredPin | None, digest: str, hits: Sequence[NotationFinding]
) -> tuple[list[NotationFinding], list[NotationFinding]]:
    """Classify findings for one file against its optional byte-pinned deferral."""
    if pin is None or not hits:
        return list(hits), []
    ok = digest == pin.sha256 and len(hits) == pin.occurrences
    if ok and {h.rule_id for h in hits} <= pin.rules:
        return [], list(hits)
    msg = f"pinned deferral of {pin.occurrences} angle-map A hit(s) expired ({len(hits)})"
    return [NotationFinding(pin.path, 0, "pog-deferral-expired", pin.reason, msg), *hits], []


def _iter_sources(root: Path, floor: int) -> Iterator[tuple[str, str, str]]:
    """Yield (relative_posix, utf8_text, sha256) for every judged PoG source."""
    for subdir in (QUARTO_DIR, CHAPTERS_DIR):
        _require((root / subdir).is_dir(), f"missing chapter directory: {root / subdir}")
    files = sorted(
        p
        for sub, pat in ((QUARTO_DIR, "*.qmd"), (CHAPTERS_DIR, "*.tex"))
        for p in (root / sub).glob(pat)
        if _CHAPTER_ID.match(p.stem) and not any(h in p.name for h in HOLDS)
    )
    _require(len(files) >= floor, f"vacuous scan: {len(files)} sources < floor {floor}")
    for path in files:
        rel = path.relative_to(root).as_posix()
        try:
            raw = path.read_bytes()
            yield rel, raw.decode("utf-8", errors="strict"), hashlib.sha256(raw).hexdigest()
        except (OSError, UnicodeDecodeError) as exc:
            raise NotationContractError(f"unreadable source {rel}: {exc}") from exc


def audit_repo_slice(repo_root: Path, *, min_sources: object = MIN_SOURCES) -> Ch03AngleMapReport:
    """Audit every Physics of Golf source under ``repo_root`` without writing."""
    _require(isinstance(repo_root, Path) and repo_root.is_dir(), f"bad repo_root: {repo_root}")
    if isinstance(min_sources, bool) or not isinstance(min_sources, int):
        raise NotationContractError(f"min_sources must be int, got {type(min_sources).__name__}")
    _require(1 <= min_sources <= MAX_SOURCES, f"min_sources out of range: {min_sources!r}")
    root = repo_root.resolve()
    verify_notation_md_contract(root / "NOTATION.md")
    pins, findings, deferred, seen = {p.path: p for p in DEFERRED_SOURCES}, [], [], set()
    for rel, body, digest in _iter_sources(root, min_sources):
        seen.add(rel)
        hard, kept = _pin_result(pins.get(rel), digest, audit_chapter_text(rel, body))
        findings.extend(hard)
        deferred.extend(kept)
    missing = sorted(p for p in pins if p not in seen)
    _require(not missing, "pinned source missing: " + ", ".join(missing))
    f_out, d_out = tuple(sorted(findings, key=_sort_key)), tuple(sorted(deferred, key=_sort_key))
    return Ch03AngleMapReport(f_out, d_out)


def verify_report_matches_repo(
    report: Ch03AngleMapReport, repo_root: Path, *, min_sources: object = MIN_SOURCES
) -> Ch03AngleMapReport:
    """Recompute the repository verdict and refuse any forged or stale report."""
    _require(isinstance(report, Ch03AngleMapReport), "report must be a Ch03AngleMapReport")
    recomputed = audit_repo_slice(repo_root, min_sources=min_sources)
    _require(report == recomputed, "supplied report does not match recomputed repository verdict")
    return recomputed


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point: 0 clean, 1 unresolved drift, 2 contract error."""
    p = argparse.ArgumentParser(description="Audit PoG Ch. 3 angle-map A collision.")
    p.add_argument("--repo-root", type=Path, default=Path("."))
    p.add_argument("--min-sources", type=int, default=MIN_SOURCES)
    args = p.parse_args(argv)
    try:
        report = audit_repo_slice(args.repo_root, min_sources=args.min_sources)
    except (NotationContractError, OSError) as exc:
        _LOGGER.error("PoG angle-map A guard cannot run: %s", exc)
        return EXIT_CONTRACT_ERROR
    for f in report.findings:
        _LOGGER.warning("%s:%d [%s] %s", f.path, f.line, f.rule_id, f.message)
    _LOGGER.info("angle-map A: %d drift, %d deferred", len(report.findings), len(report.deferred))
    return EXIT_OK if report.passed else EXIT_DRIFT


if __name__ == "__main__":
    raise SystemExit(main())
