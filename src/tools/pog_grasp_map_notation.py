"""Grasp-map uppercase G guard for The Physics of Golf (Refs #5597, pog-b F4).

NOTATION.md:203 reserves uppercase $G(x)$ for the control-affine input map.
Ch. 9 and Ch. 18 (web and print) write the bilateral grasp map as bare $G$ under signed
claim-audit reviews. This standalone guard scans all PoG chapters, byte-pins those four
bound sources until a re-review lane renames them, and rejects forged reports.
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

QUARTO_DIR: Final[str] = op.QUARTO_DIR
CHAPTERS_DIR: Final[str] = op.CHAPTERS_DIR
HOLDS: Final[tuple[str, ...]] = op.HOLDS
MIN_SOURCES: Final[int] = op.MIN_SOURCES
MAX_SOURCES: Final[int] = 10_000
SHA256_HEX_LEN: Final[int] = 64
CH09_OCCURRENCES: Final[int] = 7
CH18_OCCURRENCES: Final[int] = 2
EXIT_OK: Final[int] = 0
EXIT_DRIFT: Final[int] = 1
EXIT_CONTRACT_ERROR: Final[int] = 2
RESERVATIONS: Final[tuple[tuple[str, str], ...]] = (
    ("$G(x)$", "Input map G(x)"),
    ("uppercase G", "control-affine equations"),
)
_FM_DELIM: Final[re.Pattern[str]] = re.compile(r"^(?:---|\.\.\.)$")
_FENCE_OPEN: Final[re.Pattern[str]] = re.compile(r"^(`{3,}|~{3,})")
_CHAPTER_ID: Final[re.Pattern[str]] = re.compile(r"^(ch\d+[a-z]?)(?:_|$)")
_HEX: Final[frozenset[str]] = frozenset("0123456789abcdef")
_FIX: Final[str] = r"G_{\mathrm{grasp}} (NOTATION.md:203 reserves G(x) for input map)"
_LOGGER = logging.getLogger(__name__)

_SPECS: Final[tuple[tuple[str, str, str], ...]] = (
    (
        "pog-grasp-map-prose-bare-g",
        r"grasp\s+map\s*(?:\$|\\\()\s*(?:\\(?:bm|mathbf)\s*\{)?G\}?\s*(?:\$|\\\))",
        "bare grasp-map G in prose",
    ),
    (
        "pog-grasp-map-kernel-bare-g",
        r"\\ker\s*(?:\\(?:bm|mathbf)\s*\{)?G\}?(?![A-Za-z0-9_])",
        "bare \\ker G",
    ),
    (
        "pog-grasp-map-pseudoinverse-g",
        r"(?<![A-Za-z_\\])G\s*\^\s*\{?\s*\+\s*\}?\s*w_",
        "bare G^+ w",
    ),
    ("pog-grasp-map-null-basis-ng", r"(?<![A-Za-z_\\])N_\{?G\}?(?![A-Za-z0-9_])", "bare N_G"),
    (
        "pog-grasp-map-wrench-product-g",
        r"(?<![A-Za-z_\\])G\s*\\begin\{bmatrix\}\s*w_L",
        "bare G [w_L; w_R]",
    ),
    (
        "pog-grasp-map-transport-block-g",
        r"(?<![A-Za-z_\\])G\s*&?\s*=\s*\\begin\{bmatrix\}\s*X_L\^\*",
        "bare G=[X_L^* X_R^*]",
    ),
)
RULES: Final[tuple[op.GlyphRule, ...]] = tuple(
    op.GlyphRule(i, re.compile(p), m, _FIX) for i, p, m in _SPECS
)
_CH09_RULES: Final[frozenset[str]] = frozenset(r.rule_id for r in RULES[:4])
_CH18_RULES: Final[frozenset[str]] = frozenset(r.rule_id for r in RULES[4:])
_KNOWN_RULES: Final[frozenset[str]] = frozenset(r.rule_id for r in RULES)


def _require(condition: bool, message: str) -> None:
    """Raise ``NotationContractError`` when ``condition`` is false."""
    if not condition:
        raise NotationContractError(message)


def _sort_key(finding: NotationFinding) -> tuple[str, int, str]:
    """Return the deterministic (path, line, rule_id) ordering key."""
    return finding.path, finding.line, finding.rule_id


@dataclass(frozen=True)
class DeferredPin:
    """Claim-audit-bound source whose bare grasp-map G awaits re-review."""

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
        _require(bool(self.rules) and self.rules <= _KNOWN_RULES, "unknown pin rules")


DEFERRED_SOURCES: Final[tuple[DeferredPin, ...]] = (
    DeferredPin(
        f"{QUARTO_DIR}/ch09_parallel_mechanisms.qmd",
        "7558467ac49ba3712abb07e1cf40909a21aff7f1d555e6034edc905535787db9",
        CH09_OCCURRENCES,
        _CH09_RULES,
    ),
    DeferredPin(
        f"{CHAPTERS_DIR}/ch09_parallel_mechanisms.tex",
        "068d7fa9705afad9e2ef1cfc051e0daf016ef502e78cbde294b7e8be5b06044a",
        CH09_OCCURRENCES,
        _CH09_RULES,
    ),
    DeferredPin(
        f"{QUARTO_DIR}/ch18_inverse_dynamics_parallel.qmd",
        "08176280c1d0c461e40a511c02d2aa0b88c3c83a78225b81b5b41c33bde007ea",
        CH18_OCCURRENCES,
        _CH18_RULES,
    ),
    DeferredPin(
        f"{CHAPTERS_DIR}/ch18_inverse_dynamics_parallel.tex",
        "db8596cded0de619650cee48ca5babdb078bdf8067aa0ca3941d5ff24584a983",
        CH18_OCCURRENCES,
        _CH18_RULES,
    ),
)


@dataclass(frozen=True)
class GraspMapReport:
    """Immutable verdict whose ``passed`` flag is derived, never caller-supplied."""

    findings: tuple[NotationFinding, ...]
    deferred: tuple[NotationFinding, ...]

    def __post_init__(self) -> None:
        """Reject non-tuple, unsorted or undeclared deferred entries."""
        declared = {(pin.path, rid) for pin in DEFERRED_SOURCES for rid in pin.rules}
        for name, items in (("findings", self.findings), ("deferred", self.deferred)):
            _require(isinstance(items, tuple), f"GraspMapReport {name} must be a tuple")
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
    kept: list[str] = []
    in_fm = in_fence = False
    fence_run = ""
    for idx, line in enumerate(text.splitlines()):
        s = line.strip()
        if idx == 0 and s == "---":
            in_fm = True
            kept.append("")
        elif in_fm:
            in_fm = not _FM_DELIM.match(s)
            kept.append("")
        elif in_fence:
            in_fence = not (s.startswith(fence_run) and s == fence_run[0] * len(s))
            kept.append("")
        elif fence := _FENCE_OPEN.match(s):
            in_fence, fence_run = True, fence.group(1)
            kept.append("")
        else:
            kept.append(line)
    return kept


def verify_notation_md_contract(path: Path | None = None, *, raw_text: str | None = None) -> None:
    """Fail unless NOTATION.md still reserves uppercase G(x) for the input map."""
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
    """Return every bare grasp-map G finding in one Physics of Golf source."""
    _require(isinstance(chapter_name, str), "chapter_name must be str")
    _require(not any(h in chapter_name for h in HOLDS), f"standing hold refused: {chapter_name}")
    _require(_CHAPTER_ID.match(Path(chapter_name).stem) is not None, f"bad chapter: {chapter_name}")
    if not isinstance(text, str):
        raise NotationContractError(f"chapter text must be str, got {type(text).__name__}")
    _require(bool(text.strip()), f"chapter text for {chapter_name} must be non-empty")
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
    msg = f"pinned deferral of {pin.occurrences} grasp-map G hit(s) expired (measured {len(hits)})"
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


def audit_repo_slice(repo_root: Path, *, min_sources: object = MIN_SOURCES) -> GraspMapReport:
    """Audit every Physics of Golf source under ``repo_root`` without writing."""
    _require(
        isinstance(repo_root, Path) and repo_root.is_dir(),
        f"repo_root must be Path dir: {repo_root}",
    )
    if isinstance(min_sources, bool) or not isinstance(min_sources, int):
        raise NotationContractError(f"min_sources must be int, got {type(min_sources).__name__}")
    _require(1 <= min_sources <= MAX_SOURCES, f"min_sources out of range: {min_sources!r}")
    root = repo_root.resolve()
    verify_notation_md_contract(root / "NOTATION.md")
    pins = {pin.path: pin for pin in DEFERRED_SOURCES}
    findings: list[NotationFinding] = []
    deferred: list[NotationFinding] = []
    seen: set[str] = set()
    for rel, body, digest in _iter_sources(root, min_sources):
        seen.add(rel)
        hits = tuple(
            NotationFinding(rel, h.line, h.rule_id, h.snippet, h.message)
            for h in audit_chapter_text(Path(rel).name, body)
        )
        hard, kept = _pin_result(pins.get(rel), digest, hits)
        findings.extend(hard)
        deferred.extend(kept)
    missing = sorted(p for p in pins if p not in seen)
    _require(not missing, "pinned source missing: " + ", ".join(missing))
    return GraspMapReport(
        tuple(sorted(findings, key=_sort_key)), tuple(sorted(deferred, key=_sort_key))
    )


def verify_report_matches_repo(
    report: GraspMapReport, repo_root: Path, *, min_sources: object = MIN_SOURCES
) -> GraspMapReport:
    """Recompute the repository verdict and refuse any forged or stale report."""
    _require(isinstance(report, GraspMapReport), "report must be a GraspMapReport")
    recomputed = audit_repo_slice(repo_root, min_sources=min_sources)
    _require(report == recomputed, "supplied report does not match recomputed repository verdict")
    return recomputed


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point: 0 clean, 1 unresolved drift, 2 contract error."""
    parser = argparse.ArgumentParser(description="Audit PoG grasp-map uppercase G usage.")
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument("--min-sources", type=int, default=MIN_SOURCES)
    args = parser.parse_args(argv)
    try:
        report = audit_repo_slice(args.repo_root, min_sources=args.min_sources)
    except (NotationContractError, OSError) as exc:
        _LOGGER.error("grasp-map notation guard cannot run: %s", exc)
        return EXIT_CONTRACT_ERROR
    for f in report.findings:
        _LOGGER.warning("%s:%d [%s] %s", f.path, f.line, f.rule_id, f.message)
    _LOGGER.info(
        "grasp-map guard: %d finding(s), %d deferral(s)", len(report.findings), len(report.deferred)
    )
    return EXIT_OK if report.passed else EXIT_DRIFT


if __name__ == "__main__":
    raise SystemExit(main())
