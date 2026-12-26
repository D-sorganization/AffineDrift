"""Pre-impact clubhead speed u_h collision guard for The Physics of Golf (Refs #5597, pog-b F6).

NOTATION.md:204/:584 reserve lowercase ``u`` for the declared control input (``B(q)u``) and
NOTATION.md:339 uses ``v`` for velocity/speed. Ch. 10 (web and print) writes ``B(q)u`` for
actuator efforts while reusing ``u_h`` for pre-impact clubhead speed under a signed claim-audit
review; this guard scans all 68 PoG sources, byte-pins those 2 files, verifies the Ch. 10 1D
collision energy/momentum account, and rejects forged reports.
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import math
import re
from collections.abc import Iterator, Sequence
from dataclasses import astuple, dataclass
from pathlib import Path
from typing import Final

from src.tools import pog_constraint_operator_notation as op
from src.tools.pog_ch10_ch24_27_notation import NotationContractError, NotationFinding

QUARTO_DIR, CHAPTERS_DIR = op.QUARTO_DIR, op.CHAPTERS_DIR
HOLDS, MIN_SOURCES = op.HOLDS, op.MIN_SOURCES
MAX_SOURCES, SHA256_HEX_LEN, ACCOUNT_RTOL = 10_000, 64, 5e-4
MOMENTUM_ATOL, ENERGY_ATOL = 1e-11, 1e-10
EXIT_OK, EXIT_DRIFT, EXIT_CONTRACT_ERROR = 0, 1, 2
RESERVATIONS: Final[tuple[tuple[str, str], ...]] = (
    ("$u$", "Declared control input"),
    ("**v**", "Velocity"),
)
_FM_DELIM, _FENCE_OPEN = re.compile(r"^(?:---|\.\.\.)$"), re.compile(r"^(`{3,}|~{3,})")
_CHAPTER_ID, _HEX = re.compile(r"^(ch\d+[a-z]?)(?:_|$)"), frozenset("0123456789abcdef")
_FIX: Final[str] = r"use v_{h,0}/v_{b,0}; NOTATION.md:204 reserves u for declared control"
_LOGGER = logging.getLogger(__name__)
_U_PRE: Final[str] = r"(?:(?<![A-Za-z\\])|(?<=_[A-Za-z0-9]))u\s*\}?\s*_\s*"


def _speed_pat(plain: str, words: str) -> str:
    """Build one impact-speed collision tail: bare glyph or braced/macro-wrapped word."""
    return rf"(?:{plain}(?![A-Za-z0-9_])|\{{\s*(?:{plain}|{words}|\\(?:rm|mathrm|text)\s*\{{?\s*(?:{plain}|{words})\s*\}}?)(?:,[^{{}}]*)?\s*\}})"


_HEAD_PAT: Final[str] = _U_PRE + _speed_pat("h", "head")
_BALL_PAT: Final[str] = _U_PRE + _speed_pat("b", "ball")
HEAD_SPEED_U_RULE: Final[op.GlyphRule] = op.GlyphRule(
    "pog-u-head-speed-collision", re.compile(_HEAD_PAT), "head speed u_h collision", _FIX
)
BALL_SPEED_U_RULE: Final[op.GlyphRule] = op.GlyphRule(
    "pog-u-ball-speed-collision", re.compile(_BALL_PAT), "ball speed u_b collision", _FIX
)
RULES: Final[tuple[op.GlyphRule, ...]] = (HEAD_SPEED_U_RULE, BALL_SPEED_U_RULE)
_ALL_RULES: Final[frozenset[str]] = frozenset(r.rule_id for r in RULES)
_CH10_RULES: Final[frozenset[str]] = frozenset({HEAD_SPEED_U_RULE.rule_id})


def _require(condition: bool, message: str) -> None:
    """Raise ``NotationContractError`` when ``condition`` is false."""
    if not condition:
        raise NotationContractError(message)


def _sort_key(finding: NotationFinding) -> tuple[str, int, str]:
    """Return deterministic (path, line, rule_id) ordering key."""
    return finding.path, finding.line, finding.rule_id


def _require_real(value: object, name: str, *, allow_zero: bool = False) -> float:
    """Validate a non-bool finite real scalar against its lower bound."""
    ok = not isinstance(value, (bool, complex)) and isinstance(value, (int, float))
    _require(ok, f"{name} must be a non-bool real scalar")
    num = float(value)  # type: ignore[arg-type]
    _require(math.isfinite(num), f"{name} must be finite, got {value!r}")
    _require(num >= 0.0 if allow_zero else num > 0.0, f"{name} out of range: {num!r}")
    return num


@dataclass(frozen=True)
class ImpactInputs:
    """Validated inputs for a 1D isolated head-ball collision against a stationary ball."""

    head_mass_kg: float
    ball_mass_kg: float
    pre_head_speed_m_s: float
    cor: float

    def __post_init__(self) -> None:
        """Enforce positive masses/speed and restitution in [0, 1]."""
        _require_real(self.head_mass_kg, "head_mass_kg")
        _require_real(self.ball_mass_kg, "ball_mass_kg")
        _require_real(self.pre_head_speed_m_s, "pre_head_speed_m_s")
        restitution = _require_real(self.cor, "cor", allow_zero=True)
        _require(restitution <= 1.0, f"cor must lie in [0, 1], got {restitution!r}")


@dataclass(frozen=True)
class CollisionAccount:
    """Post-impact speeds and energy partition for a 1D isolated head-ball collision."""

    post_head_speed_m_s: float
    post_ball_speed_m_s: float
    initial_energy_j: float
    residual_head_energy_j: float
    ball_energy_j: float
    loss_energy_j: float
    ball_energy_ratio: float


def compute_head_ball_collision(params: ImpactInputs) -> CollisionAccount:
    """Compute momentum- and energy-consistent 1D collision speeds and energies."""
    _require(isinstance(params, ImpactInputs), "params must be ImpactInputs")
    m_h, m_b = float(params.head_mass_kg), float(params.ball_mass_kg)
    v_0, cor = float(params.pre_head_speed_m_s), float(params.cor)
    total = m_h + m_b
    v_h, v_b = ((m_h - cor * m_b) / total) * v_0, ((1.0 + cor) * m_h / total) * v_0
    k_0, k_h, k_b = 0.5 * m_h * v_0**2, 0.5 * m_h * v_h**2, 0.5 * m_b * v_b**2
    loss = 0.5 * ((m_h * m_b) / total) * (1.0 - cor**2) * v_0**2
    _require(abs((m_h * v_h + m_b * v_b) - m_h * v_0) <= MOMENTUM_ATOL, "momentum drift")
    _require(abs((k_h + k_b + loss) - k_0) <= ENERGY_ATOL, "energy partition drift")
    return CollisionAccount(v_h, v_b, k_0, k_h, k_b, loss, k_b / k_0)


def verify_head_ball_collision(params: ImpactInputs, reported: Sequence[float]) -> CollisionAccount:
    """Recompute the 7-field collision account and verify reported values within ACCOUNT_RTOL."""
    acct = compute_head_ball_collision(params)
    labels = ("v_h", "v_b", "K_0", "K_h", "K_b", "loss", "ratio")
    _require(len(reported) == len(labels), "reported collision account must have length 7")
    for label, exp, raw in zip(labels, astuple(acct), reported, strict=True):
        rep = _require_real(raw, label, allow_zero=True)
        rel = abs(rep - exp) / max(abs(exp), math.ulp(1.0))
        _require(rel <= ACCOUNT_RTOL, f"{label} relative error {rel:.3e} exceeds {ACCOUNT_RTOL}")
    return acct


@dataclass(frozen=True)
class DeferredPin:
    """Claim-audit-bound source whose Ch. 10 head-speed u_h awaits re-review."""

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


_CH10_HITS: Final[int] = 7
_QMD_SHA: Final[str] = "898c2d822ed899456a576e0435d8c97dfca43360c1728648c97c8194efbb709a"
_TEX_SHA: Final[str] = "b34feb15790f5be49a64d1a467babb3bbebf26202c9995667e60303a876917f2"
DEFERRED_SOURCES: Final[tuple[DeferredPin, ...]] = (
    DeferredPin(f"{QUARTO_DIR}/ch10_energy_transfer.qmd", _QMD_SHA, _CH10_HITS, _CH10_RULES),
    DeferredPin(f"{CHAPTERS_DIR}/ch10_energy_transfer.tex", _TEX_SHA, _CH10_HITS, _CH10_RULES),
)


@dataclass(frozen=True)
class Ch10HeadSpeedReport:
    """Immutable verdict whose ``passed`` flag is derived, never caller-supplied."""

    findings: tuple[NotationFinding, ...]
    deferred: tuple[NotationFinding, ...]

    def __post_init__(self) -> None:
        """Reject non-tuple, unsorted, or undeclared deferred entries."""
        declared = {(pin.path, rid) for pin in DEFERRED_SOURCES for rid in pin.rules}
        for name, items in (("findings", self.findings), ("deferred", self.deferred)):
            _require(isinstance(items, tuple), f"Ch10HeadSpeedReport {name} must be a tuple")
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
    """Fail unless NOTATION.md still reserves u for control input and v for velocity."""
    if raw_text is None:
        if path is None or not path.is_file():
            raise NotationContractError(f"missing reservation source: {path}")
        try:
            raw_text = path.read_text(encoding="utf-8", errors="strict")
        except (OSError, UnicodeDecodeError) as exc:
            raise NotationContractError(f"unreadable NOTATION.md: {exc}") from exc
    missing = [lbl for glyph, lbl in RESERVATIONS if glyph not in raw_text or lbl not in raw_text]
    _require(not missing, "NOTATION.md no longer declares " + ", ".join(missing))


def _line_findings(name: str, masked: Sequence[str], rule: op.GlyphRule) -> list[NotationFinding]:
    """Collect findings for one rule over pre-masked lines."""
    note = f"{rule.message}; {rule.fix}"
    return [
        NotationFinding(name, no, rule.rule_id, line.strip()[: op.SNIPPET_CHARS], note)
        for no, line in enumerate(masked, start=1)
        if rule.pattern.search(line)
    ]


def audit_chapter_text(chapter_name: str, text: object) -> tuple[NotationFinding, ...]:
    """Return every impact-speed u_h/u_b collision finding in one Physics of Golf source."""
    _require(isinstance(chapter_name, str), "chapter_name must be str")
    _require(not any(h in chapter_name for h in HOLDS), f"standing hold refused: {chapter_name}")
    _require(_CHAPTER_ID.match(Path(chapter_name).stem) is not None, f"bad chapter: {chapter_name}")
    if not isinstance(text, str) or not text.strip():
        raise NotationContractError(f"chapter text for {chapter_name} must be a non-empty str")
    masked = _mask_lines(text)
    hits = [f for rule in RULES for f in _line_findings(chapter_name, masked, rule)]
    return tuple(sorted(hits, key=_sort_key))


def _pin_result(
    pin: DeferredPin | None, digest: str, hits: Sequence[NotationFinding]
) -> tuple[list[NotationFinding], list[NotationFinding]]:
    """Classify findings for one file against its optional byte-pinned deferral."""
    if pin is None:
        return list(hits), []
    ok = digest == pin.sha256 and len(hits) == pin.occurrences
    if ok and {h.rule_id for h in hits} <= pin.rules:
        return [], list(hits)
    if not hits:
        return [], []
    msg = f"pinned deferral of {pin.occurrences} u_h speed hit(s) expired ({len(hits)})"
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


def audit_repo_slice(repo_root: Path, *, min_sources: object = MIN_SOURCES) -> Ch10HeadSpeedReport:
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
    return Ch10HeadSpeedReport(
        tuple(sorted(findings, key=_sort_key)), tuple(sorted(deferred, key=_sort_key))
    )


def verify_report_matches_repo(
    report: Ch10HeadSpeedReport, repo_root: Path, *, min_sources: object = MIN_SOURCES
) -> Ch10HeadSpeedReport:
    """Recompute the repository verdict and refuse any forged or stale report."""
    _require(isinstance(report, Ch10HeadSpeedReport), "report must be a Ch10HeadSpeedReport")
    recomputed = audit_repo_slice(repo_root, min_sources=min_sources)
    _require(report == recomputed, "supplied report does not match recomputed repository verdict")
    return recomputed


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point: 0 clean, 1 unresolved drift, 2 contract error."""
    parser = argparse.ArgumentParser(description="Audit PoG pre-impact head-speed u_h usage.")
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument("--min-sources", type=int, default=MIN_SOURCES)
    args = parser.parse_args(argv)
    try:
        report = audit_repo_slice(args.repo_root, min_sources=args.min_sources)
    except (NotationContractError, OSError) as exc:
        _LOGGER.error("PoG head-speed u_h guard cannot run: %s", exc)
        return EXIT_CONTRACT_ERROR
    for f in report.findings:
        _LOGGER.warning("%s:%d [%s] %s", f.path, f.line, f.rule_id, f.message)
    _LOGGER.info("u_h guard: %d findings, %d deferrals", len(report.findings), len(report.deferred))
    return EXIT_OK if report.passed else EXIT_DRIFT


if __name__ == "__main__":
    raise SystemExit(main())
