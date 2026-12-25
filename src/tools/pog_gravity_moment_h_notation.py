"""Gravity first-moment h_i guard for The Physics of Golf (Refs #5597, pog-a F8).

NOTATION.md:208/:515 reserve lowercase $h$ for the bias-load vector (N or N*m). Ch. 7/8
(web and print) overload $h_1..h_3$ for link gravity first moments (kg*m) under signed
claim-audit reviews; this guard scans all 68 PoG sources, pins those 4 files, and verifies reports.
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
MAX_SOURCES, SHA256_HEX_LEN, GRAVITY_MOMENT_RTOL = 10_000, 64, 1e-6
EXIT_OK, EXIT_DRIFT, EXIT_CONTRACT_ERROR = 0, 1, 2
RESERVATIONS: Final[tuple[tuple[str, str], ...]] = (
    (r"$h(q,\dot q,z;p)$", "Bias load h"),
    ("**$h$**", "Full bias load"),
)
_FM_DELIM, _FENCE_OPEN = re.compile(r"^(?:---|\.\.\.)$"), re.compile(r"^(`{3,}|~{3,})")
_CHAPTER_ID, _HEX = re.compile(r"^(ch\d+[a-z]?)(?:_|$)"), frozenset("0123456789abcdef")
_H_SUB: Final[str] = (
    r"(?:(?<![A-Za-z_\\])h|(?<![A-Za-z_])\\(?:bm|mathbf)\s*\{\s*h\s*\})"
    r"\s*_\s*(?:\{\s*[1-9i]\s*\}|[1-9i](?![A-Za-z0-9_]))"
)
_FIX: Final[str] = r"use \mu_{g,i} (kg*m); NOTATION.md:208 reserves h for bias load (N or N*m)"
_LOGGER = logging.getLogger(__name__)
_DEF_PAT: Final[str] = (
    _H_SUB + r"\s*=\s*(?:\\left)?\(?\s*m_(?:\{[1-9i]\}|[1-9i])"
    r"[^;\n$]*(?:r_(?:\{[1-9i]\}|[1-9i])|\\ell_\{?c\s*,\s*[1-9i]\}?|[Ll]_(?:\{[1-9i]\}|[1-9i]))"
)
_COS_PAT: Final[str] = _H_SUB + r"(?:\s|\\,)*\\cos\s*(?:\(|\\theta|q_|\\phi)"
_SIN_PAT: Final[str] = _H_SUB + r"(?:\s|\\,)*\\sin\s*(?:\(|\\theta|q_|\\phi)"
RULES: Final[tuple[op.GlyphRule, ...]] = (
    op.GlyphRule(
        "pog-gravity-moment-h-definition", re.compile(_DEF_PAT), "h_i gravity moment def", _FIX
    ),
    op.GlyphRule(
        "pog-gravity-moment-h-potential-cos", re.compile(_COS_PAT), "h_i * cos potential", _FIX
    ),
    op.GlyphRule(
        "pog-gravity-moment-h-torque-sin", re.compile(_SIN_PAT), "h_i * sin torque row", _FIX
    ),
)
_CH07_RULES: Final[frozenset[str]] = frozenset(r.rule_id for r in RULES[:2])
_ALL_RULES: Final[frozenset[str]] = frozenset(r.rule_id for r in RULES)


def _require(condition: bool, message: str) -> None:
    """Raise ``NotationContractError`` when ``condition`` is false."""
    if not condition:
        raise NotationContractError(message)


def _sort_key(f: NotationFinding) -> tuple[str, int, str]:
    """Return deterministic (path, line, rule_id) ordering key."""
    return f.path, f.line, f.rule_id


def _require_real(value: object, name: str, *, allow_zero: bool = False) -> float:
    """Validate non-bool finite real scalar and lower bound."""
    ok = not isinstance(value, (bool, complex)) and isinstance(value, (int, float))
    _require(ok, f"{name} non-bool real")
    num = float(value)  # type: ignore[arg-type]
    _require(math.isfinite(num), f"{name} must be finite, got {value!r}")
    _require(num >= 0.0 if allow_zero else num > 0.0, f"{name} out of range: {num!r}")
    return num


def compute_chain_gravity_moments(
    masses_kg: Sequence[float], com_distances_m: Sequence[float], link_lengths_m: Sequence[float]
) -> tuple[float, ...]:
    """Compute planar chain gravity first moments mu_{g,i} in kg*m (SI)."""
    n = len(masses_kg)
    _require(n >= 1 and n == len(com_distances_m) == len(link_lengths_m), "chain length mismatch")
    ms = tuple(_require_real(m, "mass_kg") for m in masses_kg)
    cs = tuple(_require_real(c, "com_distance_m", allow_zero=True) for c in com_distances_m)
    ls = tuple(_require_real(ell, "link_length_m") for ell in link_lengths_m)
    for c_i, l_i in zip(cs, ls, strict=True):
        _require(c_i <= l_i, f"com_distance_m {c_i!r} exceeds link_length_m {l_i!r}")
    return tuple(ms[i] * cs[i] + sum(ms[i + 1 :]) * ls[i] for i in range(n))


def verify_gravity_moments(
    masses_kg: Sequence[float],
    com_distances_m: Sequence[float],
    link_lengths_m: Sequence[float],
    reported_kg_m: Sequence[float],
) -> tuple[float, ...]:
    """Recompute planar gravity moments and check reported values within relative tolerance."""
    exp_all = compute_chain_gravity_moments(masses_kg, com_distances_m, link_lengths_m)
    _require(len(reported_kg_m) == len(exp_all), "reported_kg_m length mismatch")
    for idx, (exp, raw) in enumerate(zip(exp_all, reported_kg_m, strict=True), start=1):
        rep = _require_real(raw, f"reported_kg_m[{idx}]", allow_zero=True)
        rel = abs(rep - exp) / max(exp, math.ulp(1.0))
        _require(rel <= GRAVITY_MOMENT_RTOL, f"link {idx} relative error {rel:.3e}")
    return exp_all


@dataclass(frozen=True)
class DeferredPin:
    """Claim-audit-bound source whose gravity-moment h_i awaits re-review."""

    path: str
    sha256: str
    occurrences: int
    rules: frozenset[str]
    reason: str = op.DEFERRAL_REASON

    def __post_init__(self) -> None:
        """Validate pin metadata, SHA-256 hex digest and rule membership."""
        _require(isinstance(self.path, str) and bool(self.path.strip()), "pin path required")
        hex_ok = len(self.sha256) == SHA256_HEX_LEN and set(self.sha256) <= _HEX
        _require(isinstance(self.sha256, str) and hex_ok, "pin sha256 must be 64 lowercase hex")
        int_ok = not isinstance(self.occurrences, bool) and isinstance(self.occurrences, int)
        _require(int_ok and self.occurrences >= 1, f"bad pin occurrences: {self.occurrences!r}")
        _require(bool(self.rules) and self.rules <= _ALL_RULES, "unknown pin rules")


_CH07_N, _CH08_N = 2, 4
_PIN_DIGESTS: Final[tuple[tuple[str, str, int, frozenset[str]], ...]] = (
    (
        f"{QUARTO_DIR}/ch07_constraint_forces.qmd",
        "384621df01f637221d13e8f401e34b7a1b1d8a792167b301ad02b1d8749ad9a1",
        _CH07_N,
        _CH07_RULES,
    ),
    (
        f"{CHAPTERS_DIR}/ch07_constraint_forces.tex",
        "630f36f683bc828170a6eaff9e1ed31e5642ba14773032a1f07288af3a8b7672",
        _CH07_N,
        _CH07_RULES,
    ),
    (
        f"{QUARTO_DIR}/ch08_triple_pendulum.qmd",
        "f1dbd9705045f34a3e08f02b7cddc18c0f7ebe8ee1269f6e0ce4e1b0d1e55635",
        _CH08_N,
        _ALL_RULES,
    ),
    (
        f"{CHAPTERS_DIR}/ch08_triple_pendulum.tex",
        "4581468e29839f96a4601d8337e77b8899caaa231cabefb369da80f84bca7ed6",
        _CH08_N,
        _ALL_RULES,
    ),
)
DEFERRED_SOURCES: Final[tuple[DeferredPin, ...]] = tuple(DeferredPin(*r) for r in _PIN_DIGESTS)


@dataclass(frozen=True)
class GravityMomentHReport:
    """Immutable verdict whose ``passed`` flag is derived, never caller-supplied."""

    findings: tuple[NotationFinding, ...]
    deferred: tuple[NotationFinding, ...]

    def __post_init__(self) -> None:
        """Reject non-tuple, unsorted or undeclared deferred entries."""
        declared = {(pin.path, rid) for pin in DEFERRED_SOURCES for rid in pin.rules}
        for name, items in (("findings", self.findings), ("deferred", self.deferred)):
            _require(isinstance(items, tuple), f"GravityMomentHReport {name} must be a tuple")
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
        s = line.strip()
        if idx == 0 and s == "---":
            in_fm = True
        elif in_fm:
            in_fm = not _FM_DELIM.match(s)
        elif fence_run:
            fence_run = "" if s.startswith(fence_run) and s == fence_run[0] * len(s) else fence_run
        elif fence := _FENCE_OPEN.match(s):
            fence_run = fence.group(1)
        else:
            kept.append(line)
            continue
        kept.append("")
    return kept


def verify_notation_md_contract(path: Path | None = None, *, raw_text: str | None = None) -> None:
    """Fail unless NOTATION.md still reserves lowercase h for the bias-load vector."""
    if raw_text is None:
        if path is None or not path.is_file():
            raise NotationContractError(f"missing reservation source: {path}")
        try:
            raw_text = path.read_text(encoding="utf-8", errors="strict")
        except (OSError, UnicodeDecodeError) as exc:
            raise NotationContractError(f"unreadable NOTATION.md: {exc}") from exc
    missing = [lbl for g, lbl in RESERVATIONS if g not in raw_text or lbl not in raw_text]
    _require(not missing, "NOTATION.md no longer declares " + ", ".join(missing))


def audit_chapter_text(chapter_name: str, text: object) -> tuple[NotationFinding, ...]:
    """Return every gravity first-moment h_i finding in one Physics of Golf source."""
    _require(isinstance(chapter_name, str), "chapter_name must be str")
    _require(not any(h in chapter_name for h in HOLDS), f"standing hold refused: {chapter_name}")
    _require(_CHAPTER_ID.match(Path(chapter_name).stem) is not None, f"bad chapter: {chapter_name}")
    if not isinstance(text, str) or not text.strip():
        raise NotationContractError(f"chapter text for {chapter_name} must be a non-empty str")
    hits = [
        NotationFinding(
            chapter_name, no, r.rule_id, line.strip()[: op.SNIPPET_CHARS], f"{r.message}; {r.fix}"
        )
        for no, line in enumerate(_mask_lines(text), start=1)
        for r in RULES
        if r.pattern.search(line)
    ]
    return tuple(sorted(hits, key=_sort_key))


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
    msg = f"pinned deferral of {pin.occurrences} gravity-moment h_i hit(s) expired ({len(hits)})"
    return [NotationFinding(pin.path, 0, "pog-deferral-expired", pin.reason, msg), *hits], []


def _iter_sources(root: Path, floor: int) -> Iterator[tuple[str, str, str]]:
    """Yield (relative_posix, utf8_text, sha256) for every judged PoG source."""
    for d in (QUARTO_DIR, CHAPTERS_DIR):
        _require((root / d).is_dir(), f"missing chapter directory: {root / d}")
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
            body = raw.decode("utf-8", errors="strict")
        except (OSError, UnicodeDecodeError) as exc:
            raise NotationContractError(f"unreadable source {rel}: {exc}") from exc
        yield rel, body, hashlib.sha256(raw).hexdigest()


def audit_repo_slice(repo_root: Path, *, min_sources: object = MIN_SOURCES) -> GravityMomentHReport:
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
    return GravityMomentHReport(
        tuple(sorted(findings, key=_sort_key)), tuple(sorted(deferred, key=_sort_key))
    )


def verify_report_matches_repo(
    report: GravityMomentHReport, repo_root: Path, *, min_sources: object = MIN_SOURCES
) -> GravityMomentHReport:
    """Recompute the repository verdict and refuse any forged or stale report."""
    _require(isinstance(report, GravityMomentHReport), "report must be a GravityMomentHReport")
    recomputed = audit_repo_slice(repo_root, min_sources=min_sources)
    _require(report == recomputed, "supplied report does not match recomputed repository verdict")
    return recomputed


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point: 0 clean, 1 unresolved drift, 2 contract error."""
    parser = argparse.ArgumentParser(description="Audit PoG gravity-moment h_i usage.")
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument("--min-sources", type=int, default=MIN_SOURCES)
    args = parser.parse_args(argv)
    try:
        report = audit_repo_slice(args.repo_root, min_sources=args.min_sources)
    except (NotationContractError, OSError) as exc:
        _LOGGER.error("gravity-moment h_i guard cannot run: %s", exc)
        return EXIT_CONTRACT_ERROR
    for f in report.findings:
        _LOGGER.warning("%s:%d [%s] %s", f.path, f.line, f.rule_id, f.message)
    _LOGGER.info("h_i guard: %d findings, %d deferrals", len(report.findings), len(report.deferred))
    return EXIT_OK if report.passed else EXIT_DRIFT


if __name__ == "__main__":
    raise SystemExit(main())
