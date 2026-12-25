"""COM-position c_i guard for The Physics of Golf (Refs #5597, pog-a F8).

NOTATION.md's Physics of Golf table fixes ``$c$``/``$c_i$`` as the velocity-bias
(Christoffel) vector -- "Not a COM distance" -- and reserves ``r, x`` for Position.
Chapter 6 still names the COM *position* with the bias glyph (``c_1&=r_1(\\cos q_1,
\\sin q_1)^T`` and the energy ``\\|\\dot c_i\\|^2``) while Ch. 3/4/5/8 keep ``c_i`` for
bias components only, so Ch. 6 is the single surviving overload of the listed ``c``
collision. Both Ch. 6 sources sit under signed claim-audit routes in
``data/trust/claim_audit_inventory.json`` (measured 2026-12-25: disk bytes == git blob
bytes == ledger digest), so the rename is deferred to a re-review lane and pinned here
to those exact bytes; every other source is judged live, and a moved pin yields
``pog-deferral-expired`` beside its leftover drift, so the deferral can neither outlive
the rename nor rot silently. Masked-line scanning follows
``pog_constraint_operator_notation``; both patterns are math-shaped.

    python -m src.tools.pog_com_position_c_notation [--repo-root PATH] [--min-sources N]
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from src.tools import pog_constraint_operator_notation as op
from src.tools.pog_ch10_ch24_27_notation import NotationContractError, NotationFinding

QUARTO_DIR, CHAPTERS_DIR = op.QUARTO_DIR, op.CHAPTERS_DIR
HOLDS, MIN_SOURCES = op.HOLDS, op.MIN_SOURCES
SNIPPET_CHARS, DEFERRAL_REASON = op.SNIPPET_CHARS, op.DEFERRAL_REASON
MAX_SOURCES = 10_000
EXIT_OK, EXIT_DRIFT, EXIT_CONTRACT_ERROR = 0, 1, 2
#: Rows NOTATION.md must still carry for this contract to exist at all.
RESERVATIONS: Final[tuple[tuple[str, str], ...]] = (
    ("$c_i$", "Velocity-bias"),
    ("**r, x**", "Position"),
)
_FM_DELIM: Final[re.Pattern[str]] = re.compile(r"^(?:---|\.\.\.)$")
_FENCE_OPEN: Final[re.Pattern[str]] = re.compile(r"^(`{3,}|~{3,})")
_CHAPTER_ID: Final[re.Pattern[str]] = re.compile(r"^(ch\d+[a-z]?)(?:_|$)")
_SUB: Final[str] = r"_\{?\s*(?:[1-9]|i)\s*\}?"
_GLYPH: Final[str] = r"(?:c|\\(?:bm|mathbf)\s*\{\s*c\s*\})"
_DEF_PAT: Final[str] = (
    r"(?<![A-Za-z_\\])" + _GLYPH + _SUB + r"\s*&?\s*=\s*[^;$]*\(\\cos[^)]*\)\s*\^\s*(?:T|\\top)"
)
_NORM_PAT: Final[str] = (
    r"(?:\\left\s*)?(?:\\\||\\l[vlV]ert)\s*\\dot\s*\{?\s*(?<![A-Za-z_\\])" + _GLYPH + _SUB
)
_FIX: Final[str] = (
    "x_i (NOTATION.md reserves r/x for Position and fixes c_i as the velocity-bias glyph)"
)
_LOGGER = logging.getLogger(__name__)

RULES: Final[tuple[op.GlyphRule, ...]] = (
    op.GlyphRule(
        "pog-com-position-vector-c-definition",
        re.compile(_DEF_PAT),
        "the COM position vector is named with the reserved bias glyph c_i",
        _FIX,
    ),
    op.GlyphRule(
        "pog-com-position-velocity-norm-c-dot",
        re.compile(_NORM_PAT),
        "the translational energy norms the velocity of a c_i position",
        _FIX,
    ),
)
_ALL_RULES: Final[frozenset[str]] = frozenset(rule.rule_id for rule in RULES)


def _require(condition: bool, message: str) -> None:
    """Raise ``NotationContractError`` when ``condition`` is false."""
    if not condition:
        raise NotationContractError(message)


def _sort_key(finding: NotationFinding) -> tuple[str, int, str]:
    """Return the deterministic (path, line, rule_id) ordering key."""
    return finding.path, finding.line, finding.rule_id


@dataclass(frozen=True)
class DeferredPin:
    """One claim-audit-bound source whose COM-position c_i awaits re-review."""

    path: str
    sha256: str
    occurrences: int
    rules: frozenset[str]
    reason: str = DEFERRAL_REASON

    def __post_init__(self) -> None:
        """Validate path, 64-hex digest, positive int count and known rule ids."""
        _require(isinstance(self.path, str) and bool(self.path.strip()), "pin path required")
        _require(isinstance(self.reason, str) and bool(self.reason.strip()), "pin reason required")
        hex_ok = len(self.sha256) == 64 and set(self.sha256) <= _HEX
        _require(hex_ok, "pin sha256 must be 64 lowercase hex")
        _require(
            not isinstance(self.occurrences, bool) and isinstance(self.occurrences, int),
            f"bad pin occurrences type: {type(self.occurrences).__name__}",
        )
        _require(self.occurrences >= 1, f"bad pin occurrences: {self.occurrences!r}")
        _require(bool(self.rules) and self.rules <= _ALL_RULES, "unknown pin rules")


_HEX: Final[frozenset[str]] = frozenset("0123456789abcdef")
#: Measured on main 2026-12-25: 2 vector definitions + 1 dot-norm per edition.
_PIN_TABLE: Final[tuple[tuple[str, str, int, frozenset[str]], ...]] = (
    (
        f"{QUARTO_DIR}/ch06_zero_torque_counterfactual.qmd",
        "f5245175cd1285d4d8ac8943f8d7a1accfd4c8f2dc357204ea07302e014498ad",
        3,
        _ALL_RULES,
    ),
    (
        f"{CHAPTERS_DIR}/ch06_zero_torque_counterfactual.tex",
        "e2ece2b391e4ac0a05ceb232d937dcf8b4d23b90b629616ac22d6097396de8a7",
        3,
        _ALL_RULES,
    ),
)
DEFERRED_SOURCES: Final[tuple[DeferredPin, ...]] = tuple(DeferredPin(*row) for row in _PIN_TABLE)


@dataclass(frozen=True)
class ComPositionReport:
    """Immutable verdict whose ``passed`` flag is derived, never caller-supplied."""

    findings: tuple[NotationFinding, ...]
    deferred: tuple[NotationFinding, ...]

    def __post_init__(self) -> None:
        """Reject non-tuple items, unordered lists and undeclared deferrals."""
        declared = {(pin.path, rid) for pin in DEFERRED_SOURCES for rid in pin.rules}
        for name, items in (("findings", self.findings), ("deferred", self.deferred)):
            _require(isinstance(items, tuple), f"ComPositionReport {name} must be a tuple")
            _require(all(isinstance(i, NotationFinding) for i in items), f"bad {name} item")
            _require([_sort_key(i) for i in items] == sorted(map(_sort_key, items)), "sorted")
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
    kept: list[str] = []
    in_fm = in_fence = False
    fence_run = ""
    for number, line in enumerate(text.splitlines()):
        stripped = line.strip()
        if number == 0 and stripped == "---":
            in_fm = True
            kept.append("")
            continue
        if in_fm:
            in_fm = not bool(_FM_DELIM.match(stripped))
            kept.append("")
            continue
        if in_fence:
            if stripped.startswith(fence_run) and stripped == fence_run[0] * len(stripped):
                in_fence = False
            kept.append("")
            continue
        fence = _FENCE_OPEN.match(stripped)
        if fence:
            in_fence, fence_run = True, fence.group(1)
            kept.append("")
            continue
        kept.append(line)
    _require(len(kept) == len(text.splitlines()), "line masking changed the line count")
    return kept


def verify_notation_md_contract(path: Path | None = None, *, raw_text: str | None = None) -> None:
    """Fail unless NOTATION.md still reserves the bias and position glyphs."""
    if raw_text is None:
        if path is None or not path.is_file():
            raise NotationContractError(f"missing reservation source: {path}")
        try:
            raw_text = path.read_text(encoding="utf-8", errors="strict")
        except (OSError, UnicodeDecodeError) as exc:
            raise NotationContractError(f"unreadable NOTATION.md: {exc}") from exc
    missing = [label for glyph, label in RESERVATIONS if glyph not in raw_text]
    _require(not missing, "NOTATION.md no longer declares " + ", ".join(missing))


def audit_chapter_text(chapter_name: str, text: object) -> tuple[NotationFinding, ...]:
    """Return every COM-position c_i finding in one Physics of Golf source.

    Preconditions:
        ``chapter_name`` is a ``ch<digits><letter>?`` PoG chapter file name free of
        standing holds and ``text`` is that file's non-empty decoded source.
    """
    _require(isinstance(chapter_name, str), "chapter_name must be str")
    _require(not any(h in chapter_name for h in HOLDS), f"standing hold refused: {chapter_name}")
    _require(
        _CHAPTER_ID.match(Path(chapter_name).stem) is not None,
        f"bad chapter: {chapter_name}",
    )
    if not isinstance(text, str):
        raise NotationContractError(f"chapter text must be str, got {type(text).__name__}")
    _require(bool(text.strip()), f"chapter text for {chapter_name} must be non-empty")
    hits = [
        NotationFinding(
            chapter_name,
            number,
            rule.rule_id,
            line.strip()[:SNIPPET_CHARS],
            f"{rule.message}; use {rule.fix}",
        )
        for number, line in enumerate(_mask_lines(text), start=1)
        for rule in RULES
        if rule.pattern.search(line)
    ]
    return tuple(sorted(hits, key=_sort_key))


def _pin_result(
    pin: DeferredPin | None, digest: str, hits: Sequence[NotationFinding]
) -> tuple[list[NotationFinding], list[NotationFinding]]:
    """Return (hard findings, deferrals) for one source against its byte pin."""
    if pin is None:
        return list(hits), []
    if digest == pin.sha256 and len(hits) == pin.occurrences:
        return [], list(hits)
    if not hits:
        return [], []
    stale = NotationFinding(
        pin.path,
        0,
        "pog-deferral-expired",
        pin.reason,
        f"pinned deferral of {pin.occurrences} COM-position c_i hit(s) for rules "
        f"{', '.join(sorted(pin.rules))} no longer matches the source bytes "
        f"(measured {len(hits)}); finish the x_i rename or re-pin with evidence",
    )
    return [stale, *hits], []


def _sources(root: Path, floor: int) -> Iterator[tuple[str, str, str]]:
    """Yield (relative_posix, utf8_text, sha256) for every judged PoG source."""
    for directory in (QUARTO_DIR, CHAPTERS_DIR):
        _require((root / directory).is_dir(), f"missing chapter directory: {root / directory}")
    files = sorted(
        path
        for sub, pattern in ((QUARTO_DIR, "*.qmd"), (CHAPTERS_DIR, "*.tex"))
        for path in (root / sub).glob(pattern)
        if _CHAPTER_ID.match(path.stem) and not any(h in path.name for h in HOLDS)
    )
    _require(len(files) >= floor, f"vacuous scan: {len(files)} sources < floor {floor}")
    for path in files:
        relative = path.relative_to(root).as_posix()
        try:
            raw = path.read_bytes()
            body = raw.decode("utf-8", errors="strict")
        except (OSError, UnicodeDecodeError) as exc:
            raise NotationContractError(f"unreadable source {relative}: {exc}") from exc
        yield relative, body, hashlib.sha256(raw).hexdigest()


def audit_repo_slice(repo_root: Path, *, min_sources: object = MIN_SOURCES) -> ComPositionReport:
    """Audit every Physics of Golf source below ``repo_root``; never writes.

    Preconditions:
        ``repo_root`` is an existing directory holding the PoG sources and NOTATION.md
        and ``min_sources`` is an ``int`` in ``[1, 10000]``; a bool, NaN, inf, a float
        or a string raises, as does a missing pinned source.
    """
    _require(isinstance(repo_root, Path), f"repo_root must be Path, got {type(repo_root).__name__}")
    _require(repo_root.is_dir(), f"repo_root is not a directory: {repo_root}")
    if isinstance(min_sources, bool) or not isinstance(min_sources, int):
        raise NotationContractError(f"min_sources must be an int, got {type(min_sources).__name__}")
    _require(1 <= min_sources <= MAX_SOURCES, f"min_sources out of range: {min_sources!r}")
    root = repo_root.resolve()
    verify_notation_md_contract(root / "NOTATION.md")
    pins = {pin.path: pin for pin in DEFERRED_SOURCES}
    findings: list[NotationFinding] = []
    deferred: list[NotationFinding] = []
    seen: set[str] = set()
    for relative, body, digest in _sources(root, min_sources):
        seen.add(relative)
        hits = tuple(
            NotationFinding(relative, h.line, h.rule_id, h.snippet, h.message)
            for h in audit_chapter_text(Path(relative).name, body)
        )
        hard, kept = _pin_result(pins.get(relative), digest, hits)
        findings.extend(hard)
        deferred.extend(kept)
    missing = sorted(pin.path for pin in DEFERRED_SOURCES if pin.path not in seen)
    _require(not missing, "pinned source missing from the scan scope: " + ", ".join(missing))
    return ComPositionReport(
        findings=tuple(sorted(findings, key=_sort_key)),
        deferred=tuple(sorted(deferred, key=_sort_key)),
    )


def verify_report_matches_repo(
    report: ComPositionReport, repo_root: Path, *, min_sources: object = MIN_SOURCES
) -> ComPositionReport:
    """Recompute the repository verdict and refuse any forged or stale report."""
    _require(isinstance(report, ComPositionReport), "report must be a ComPositionReport")
    recomputed = audit_repo_slice(repo_root, min_sources=min_sources)
    _require(report == recomputed, "supplied report does not match recomputed repository verdict")
    return recomputed


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point: 0 clean, 1 unresolved drift, 2 contract error."""
    parser = argparse.ArgumentParser(description="Audit PoG COM-position c_i usage.")
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument("--min-sources", type=int, default=MIN_SOURCES)
    args = parser.parse_args(argv)
    try:
        report = audit_repo_slice(args.repo_root, min_sources=args.min_sources)
    except (NotationContractError, OSError) as exc:
        _LOGGER.error("COM-position c_i guard cannot run: %s", exc)
        return EXIT_CONTRACT_ERROR
    for finding in report.findings:
        _LOGGER.warning(
            "%s:%d [%s] %s", finding.path, finding.line, finding.rule_id, finding.message
        )
    _LOGGER.info(
        "COM-position c_i guard: %d finding(s), %d pinned deferral(s)",
        len(report.findings),
        len(report.deferred),
    )
    return EXIT_OK if report.passed else EXIT_DRIFT


if __name__ == "__main__":
    raise SystemExit(main())
