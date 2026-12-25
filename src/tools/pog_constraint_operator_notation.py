"""Constraint-operator glyph contract for The Physics of Golf (Refs #5597, pog-a F8, pog-c F2, pog-d F2).

NOTATION.md:513 fixes the constraint Jacobian as $J_c$ ("Not $A$ unless the meaning is
stated in a chapter-local note"), NOTATION.md:746 the constraint inverse inertia as
$K_c=J_cM^{-1}J_c^\\top$, and NOTATION.md:750 the constrained acceleration operator as
$\\mathcal H_M$ -- "not a projector" -- while $P_W$ is the metric projector and $W$ the
weight. Ch. 9, 9b, 19, 21, 22, 23, 30 and 30b were harmonised to those glyphs; Ch. 6 and
Ch. 8 still write the lock Jacobian $A$ (its KKT saddle block, its $A^T\\lambda$ reaction,
its zero-power condition) and Ch. 6 still writes $Aa=b$. All four sources sit under signed
claim-audit routes in ``data/trust/claim_audit_inventory.json`` (measured 2026-12-25: disk
bytes == blob bytes == ledger digest), so renaming them here would expire a scientific
review an implementation lane must not re-sign. The rename is deferred and every deferral
is pinned to those exact bytes and re-verified on each scan.

Every other Physics of Golf source -- web ``.qmd`` and print ``.tex`` alike -- is judged
live, so no further chapter can reintroduce $A$, $K=AM^{-1}A^T$, $P=M^{-1}-\\dots$ or
$W=M^{-1}$ for these operators. A pinned file whose bytes move is judged like any other:
leftover drift stays a hard finding next to ``pog-deferral-expired``, which names the stale
pin, so the deferral can neither outlive the rename nor rot silently.

The scan judges masked source lines rather than math spans: the shared span extractor was
measured to skip Ch. 6's KKT line (an unbalanced display delimiter earlier in that file),
which would make this guard fail open. Every pattern is math-shaped, so prose, YAML
frontmatter and fenced code carry no match.

It is deliberately standalone -- the book-wide glyph rules live in
``data/agent/symbol_registry.json`` and run under ``scripts/check_notation.py`` (owned by
the held PR #6012), and NOTATION.md is reserved prose. Nothing here reads or writes either.

    python -m src.tools.pog_constraint_operator_notation [--repo-root PATH] [--min-sources N]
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

from src.tools.pog_ch10_ch24_27_notation import NotationContractError, NotationFinding

QUARTO_DIR: Final[str] = "articles/The_Physics_of_Golf/quarto"
CHAPTERS_DIR: Final[str] = "articles/The_Physics_of_Golf/chapters"
#: Floor on judged sources; below it the scan would pass vacuously.
MIN_SOURCES: Final[int] = 40
#: Paths this slice must never read or judge (standing holds owned elsewhere).
HOLDS: Final[tuple[str, ...]] = (
    "_ch06bbb_forward_modal_shaft.qmd",
    "ch15_shaft_memory.qmd",
)
SNIPPET_CHARS: Final[int] = 160
#: Rows NOTATION.md must still carry for this contract to exist at all.
RESERVATIONS: Final[tuple[tuple[str, str], ...]] = (
    ("$J_c$", "Constraint Jacobian"),
    ("$K_c$", "Constraint inverse inertia"),
    ("$\\mathcal{H}_M$", "not a projector"),
    ("$P_W$", "Projector onto"),
)
DEFERRAL_REASON: Final[str] = (
    "claim-audit review re-sign required (data/trust/claim_audit_inventory.json)"
)
_FRONTMATTER_DELIM: Final[re.Pattern[str]] = re.compile(r"^(?:---|\.\.\.)$")
_FENCE_OPEN: Final[re.Pattern[str]] = re.compile(r"^(`{3,}|~{3,})")
_CHAPTER_ID: Final[re.Pattern[str]] = re.compile(r"^(ch\d+[a-z]?)(?:_|$)")
_HEX: Final[frozenset[str]] = frozenset("0123456789abcdef")
_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class GlyphRule:
    """One superseded spelling and the canonical spelling it must become."""

    rule_id: str
    pattern: re.Pattern[str]
    message: str
    fix: str


def _spec(rule_id: str, pattern: str, message: str, fix: str) -> GlyphRule:
    """Build a ``GlyphRule``, compiling its pattern once at import."""
    try:
        compiled = re.compile(pattern)
    except re.error as exc:
        raise NotationContractError(f"rule {rule_id} has an invalid regex: {exc}") from exc
    return GlyphRule(rule_id, compiled, message, fix)


_A_JACOBIAN: Final[str] = "NOTATION.md:513 fixes the constraint Jacobian as J_c"

RULES: Final[tuple[GlyphRule, ...]] = (
    _spec(
        "pog-constraint-reaction-a-transpose",
        r"(?<![A-Za-z_\\])A\s*(?:\(\s*[A-Za-z]\s*\))?\s*\^\s*\{?\s*(?:\\mathsf\s*\{?\s*T\s*\}?|T)\s*\}?\s*\\lambda",
        "the constraint reaction is written with A, the superseded Jacobian glyph",
        rf"J_c^{{\mathsf T}}\lambda ({_A_JACOBIAN})",
    ),
    _spec(
        "pog-kkt-saddle-a",
        r"M\s*&\s*-\s*A\s*\^T\s*\\\\\s*A\s*&\s*0",
        "the KKT saddle block names its constraint Jacobian A",
        rf"M&-J_c^T\\J_c&0 ({_A_JACOBIAN})",
    ),
    _spec(
        "pog-constraint-power-a-v",
        r"\\lambda\s*\^\s*\{?T\}?\s*A\s*v",
        "the multiplier power is written against A instead of the constraint Jacobian",
        rf"\lambda^T J_c v ({_A_JACOBIAN})",
    ),
    _spec(
        "pog-constraint-null-condition-a",
        r"(?<![A-Za-z_\\])A\s*v\s*=\s*0",
        "the feasibility condition is written with A instead of the constraint Jacobian",
        rf"J_c v=0 ({_A_JACOBIAN})",
    ),
    _spec(
        "pog-acceleration-constraint-a-a",
        r"(?<![A-Za-z_\\])A\s*a\s*=\s*b",
        "the acceleration-level constraint is written with A instead of J_c",
        rf"J_c a=b ({_A_JACOBIAN})",
    ),
    _spec(
        "pog-constraint-jacobian-definition-a",
        r"(?<![A-Za-z_\\])A\s*=\s*\(\s*0\s*,\s*0\s*,\s*1\s*\)",
        "a lock constraint Jacobian is defined with the glyph A",
        rf"J_c=(0,0,1) ({_A_JACOBIAN})",
    ),
    _spec(
        "pog-schur-complement-a",
        r"(?<![A-Za-z_\\])[KW]\s*&?\s*=\s*A\s*M\^\{-1\}\s*A",
        "the constraint inverse inertia is written from A instead of J_c",
        r"K_c=J_cM^{-1}J_c^{\mathsf T} (NOTATION.md:746)",
    ),
    _spec(
        "pog-inverse-inertia-operator-w",
        r"(?<![A-Za-z_\\])W\s*&?\s*=\s*M\^\{-1\}",
        "the inverse-mass operator is written with W, which is the metric weight",
        r"M^{-1} or \mathcal H_M (NOTATION.md reserves W for the metric)",
    ),
    _spec(
        "pog-constrained-operator-p",
        r"(?<![A-Za-z_\\])P\s*&?\s*=\s*M\^\{-1\}",
        "the constrained acceleration operator is written with P, the projector glyph",
        r"\mathcal H_M (NOTATION.md:750 says that operator is not a projector)",
    ),
)

#: The Ch. 6 / Ch. 8 drift a re-review lane owns: path, signed bytes, count, rules.
_CH08_RULES: Final[tuple[str, ...]] = (
    "pog-constraint-jacobian-definition-a",
    "pog-kkt-saddle-a",
    "pog-constraint-power-a-v",
    "pog-constraint-null-condition-a",
    "pog-constraint-reaction-a-transpose",
)
_CH06_RULES: Final[tuple[str, ...]] = ("pog-kkt-saddle-a", "pog-acceleration-constraint-a-a")
_PIN_TABLE: Final[tuple[tuple[str, str, int, tuple[str, ...]], ...]] = (
    (
        f"{QUARTO_DIR}/ch06_zero_torque_counterfactual.qmd",
        "f5245175cd1285d4d8ac8943f8d7a1accfd4c8f2dc357204ea07302e014498ad",
        2,
        _CH06_RULES,
    ),
    (
        f"{QUARTO_DIR}/ch08_triple_pendulum.qmd",
        "f1dbd9705045f34a3e08f02b7cddc18c0f7ebe8ee1269f6e0ce4e1b0d1e55635",
        5,
        _CH08_RULES,
    ),
    (
        f"{CHAPTERS_DIR}/ch06_zero_torque_counterfactual.tex",
        "e2ece2b391e4ac0a05ceb232d937dcf8b4d23b90b629616ac22d6097396de8a7",
        2,
        _CH06_RULES,
    ),
    (
        f"{CHAPTERS_DIR}/ch08_triple_pendulum.tex",
        "4581468e29839f96a4601d8337e77b8899caaa231cabefb369da80f84bca7ed6",
        5,
        _CH08_RULES,
    ),
)


@dataclass(frozen=True)
class DeferredSource:
    """One bound source whose measured drift a re-review lane owns."""

    path: str
    sha256: str
    occurrences: int
    rules: frozenset[str]
    reason: str = DEFERRAL_REASON

    def __post_init__(self) -> None:
        """Reject a pin that cannot be checked against bytes and known rule ids."""
        for name, value in (("path", self.path), ("reason", self.reason)):
            if not isinstance(value, str) or not value.strip():
                raise NotationContractError(f"DeferredSource {name} must be a non-empty str")
        if not isinstance(self.sha256, str) or len(self.sha256) != 64:
            raise NotationContractError("DeferredSource sha256 must be 64 lowercase hex chars")
        if not set(self.sha256) <= _HEX:
            raise NotationContractError("DeferredSource sha256 must be lowercase hex")
        if isinstance(self.occurrences, bool) or not isinstance(self.occurrences, int):
            raise NotationContractError(
                f"DeferredSource occurrences must be an int, got {type(self.occurrences).__name__}"
            )
        if self.occurrences < 1:
            raise NotationContractError(
                f"DeferredSource occurrences must be positive, got {self.occurrences}"
            )
        known = {rule.rule_id for rule in RULES}
        if not isinstance(self.rules, frozenset) or not self.rules or not self.rules <= known:
            raise NotationContractError("DeferredSource rules must be known non-empty rule ids")


DEFERRED_SOURCES: Final[tuple[DeferredSource, ...]] = tuple(
    DeferredSource(path, sha256, occurrences, frozenset(rules))
    for path, sha256, occurrences, rules in _PIN_TABLE
)


@dataclass(frozen=True)
class ConstraintOperatorReport:
    """Immutable verdict; ``passed`` is derived from the findings, never supplied (ENS-01)."""

    findings: tuple[NotationFinding, ...]
    deferred: tuple[NotationFinding, ...]

    def __post_init__(self) -> None:
        """Reject a non-tuple list, an unordered list or an undeclared deferral."""
        for name, value in (("findings", self.findings), ("deferred", self.deferred)):
            if not isinstance(value, tuple):
                raise NotationContractError(f"ConstraintOperatorReport {name} must be a tuple")
            if not all(isinstance(item, NotationFinding) for item in value):
                raise NotationContractError(
                    f"ConstraintOperatorReport {name} must hold NotationFinding items"
                )
        order = [_sort_key(finding) for finding in self.findings]
        if order != sorted(order):
            raise NotationContractError(
                "ConstraintOperatorReport findings are not sorted deterministically"
            )
        declared = {(pin.path, rule_id) for pin in DEFERRED_SOURCES for rule_id in pin.rules}
        for finding in self.deferred:
            if (finding.path, finding.rule_id) not in declared:
                raise NotationContractError(
                    "ConstraintOperatorReport defers an undeclared finding: "
                    f"{finding.path}:{finding.line} {finding.rule_id}"
                )

    @property
    def passed(self) -> bool:
        """True exactly when every measured violation sits under a live pin."""
        return not self.findings


def rule_ids() -> tuple[str, ...]:
    """Return every rule id in declaration order."""
    return tuple(rule.rule_id for rule in RULES)


def _require(condition: bool, message: str) -> None:
    """Raise ``NotationContractError(message)`` when ``condition`` is false."""
    if not condition:
        raise NotationContractError(message)


def _sort_key(finding: NotationFinding) -> tuple[str, int, str]:
    """Return the deterministic (path, line, rule_id) ordering key (ENS-01)."""
    return finding.path, finding.line, finding.rule_id


def _masked_lines(text: str) -> list[str]:
    """Blank YAML frontmatter and fenced code while preserving every line number."""
    kept: list[str] = []
    in_frontmatter = in_fence = False
    fence_run = ""
    for number, line in enumerate(text.splitlines()):
        stripped = line.strip()
        if number == 0 and stripped == "---":
            in_frontmatter = True
            kept.append("")
            continue
        if in_frontmatter:
            in_frontmatter = not _FRONTMATTER_DELIM.match(stripped)
            kept.append("")
            continue
        if in_fence:
            # CommonMark: a closing run is the same character and at least as long.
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
    """Fail unless NOTATION.md still carries every glyph row this guard enforces.

    Raises:
        NotationContractError: No source was given, it is unreadable, or a reserved
            row was dropped or reworded away.
    """
    if raw_text is None:
        if path is None:
            raise NotationContractError("verify_notation_md_contract needs a path or raw_text")
        _require(path.is_file(), f"missing reservation source: {path}")
        try:
            raw_text = path.read_text(encoding="utf-8", errors="strict")
        except (OSError, UnicodeDecodeError) as exc:
            raise NotationContractError(f"unreadable reservation source {path}: {exc}") from exc
    missing = sorted(
        {label for glyph, label in RESERVATIONS if glyph not in raw_text or label not in raw_text}
    )
    _require(not missing, "NOTATION.md no longer declares " + ", ".join(missing))


def audit_chapter_text(chapter_name: str, text: object) -> tuple[NotationFinding, ...]:
    """Return every superseded constraint-operator spelling in one source.

    Preconditions:
        ``chapter_name`` names a Physics of Golf chapter file and ``text`` is that
        file's non-empty decoded source. Only masked (non-frontmatter, non-fenced) lines
        are judged, and each pattern is math-shaped.
    """
    _require(
        _CHAPTER_ID.match(Path(chapter_name).stem) is not None,
        f"cannot derive a Physics of Golf chapter id from {chapter_name!r}",
    )
    if not isinstance(text, str):
        raise NotationContractError(f"chapter text must be str, got {type(text).__name__}")
    _require(bool(text.strip()), f"chapter text for {chapter_name} must be non-empty")
    findings: list[NotationFinding] = []
    for number, line in enumerate(_masked_lines(text), start=1):
        for rule in RULES:
            if rule.pattern.search(line):
                findings.append(
                    NotationFinding(
                        chapter_name,
                        number,
                        rule.rule_id,
                        line.strip()[:SNIPPET_CHARS],
                        f"{rule.message}; use {rule.fix}",
                    )
                )
    return tuple(sorted(findings, key=_sort_key))


def _pin_result(
    pin: DeferredSource | None, digest: str, hits: Sequence[NotationFinding]
) -> tuple[list[NotationFinding], list[NotationFinding]]:
    """Return (hard findings, deferrals) for one source against its pin."""
    if pin is None:
        return list(hits), []
    if digest == pin.sha256 and len(hits) == pin.occurrences:
        return [], list(hits)
    if not hits:
        # The rename landed; the stale row is dead weight and the pin test says so.
        return [], []
    stale = NotationFinding(
        pin.path,
        0,
        "pog-deferral-expired",
        pin.reason,
        f"pinned deferral of {pin.occurrences} occurrence(s) for rules "
        f"{', '.join(sorted(pin.rules))} no longer matches the source bytes "
        f"(measured {len(hits)}); finish the J_c rename or re-pin with evidence",
    )
    return [stale, *hits], []


def _sources(root: Path, floor: int) -> Iterator[tuple[str, str, str]]:
    """Yield (relative path, text, sha256) for every judged source below ``root``."""
    for directory in (QUARTO_DIR, CHAPTERS_DIR):
        _require((root / directory).is_dir(), f"missing chapter directory: {root / directory}")
    web = sorted(
        path
        for path in (root / QUARTO_DIR).glob("*.qmd")
        if _CHAPTER_ID.match(path.stem) and not any(hold in path.name for hold in HOLDS)
    )
    book = sorted(
        path
        for path in (root / CHAPTERS_DIR).glob("*.tex")
        if _CHAPTER_ID.match(path.stem) and not any(hold in path.name for hold in HOLDS)
    )
    total = len(web) + len(book)
    _require(
        total >= floor,
        f"constraint-operator scan is vacuous: {total} sources found, floor is {floor}",
    )
    for path in web + book:
        relative = path.relative_to(root).as_posix()
        try:
            raw = path.read_bytes()
        except OSError as exc:
            raise NotationContractError(f"unreadable source {relative}: {exc}") from exc
        try:
            body = raw.decode("utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            raise NotationContractError(f"source {relative} is not valid UTF-8: {exc}") from exc
        yield relative, body, hashlib.sha256(raw).hexdigest()


def audit_repo_slice(
    repo_root: Path, *, min_sources: object = MIN_SOURCES
) -> ConstraintOperatorReport:
    """Audit every Physics of Golf source below ``repo_root``; never writes.

    Preconditions:
        ``repo_root`` is an existing directory holding the PoG sources and NOTATION.md,
        and ``min_sources`` is an ``int`` in ``[1, 10000]``. A bool, NaN, inf, a float, a
        string or an out-of-range floor raises, as does a missing pinned source.
    """
    _require(
        isinstance(repo_root, Path), f"repo_root must be a Path, got {type(repo_root).__name__}"
    )
    _require(repo_root.is_dir(), f"repo_root is not a directory: {repo_root}")
    if isinstance(min_sources, bool) or not isinstance(min_sources, int):
        raise NotationContractError(f"min_sources must be an int, got {type(min_sources).__name__}")
    _require(1 <= min_sources <= 10_000, f"min_sources out of range: {min_sources!r}")
    root = repo_root.resolve()
    verify_notation_md_contract(root / "NOTATION.md")
    findings: list[NotationFinding] = []
    deferred: list[NotationFinding] = []
    present: set[str] = set()
    for relative, body, digest in _sources(root, min_sources):
        present.add(relative)
        hits = tuple(
            NotationFinding(relative, hit.line, hit.rule_id, hit.snippet, hit.message)
            for hit in audit_chapter_text(Path(relative).name, body)
        )
        hard, accepted = _pin_result(
            next((pin for pin in DEFERRED_SOURCES if pin.path == relative), None), digest, hits
        )
        findings.extend(hard)
        deferred.extend(accepted)
    missing = sorted(pin.path for pin in DEFERRED_SOURCES if pin.path not in present)
    _require(not missing, "pinned source is missing from the scan scope: " + ", ".join(missing))
    return ConstraintOperatorReport(
        findings=tuple(sorted(findings, key=_sort_key)),
        deferred=tuple(sorted(deferred, key=_sort_key)),
    )


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point: 0 clean, 1 unresolved drift, 2 contract error."""
    parser = argparse.ArgumentParser(description="Audit PoG constraint-operator glyphs.")
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument("--min-sources", type=int, default=MIN_SOURCES)
    args = parser.parse_args(argv)
    try:
        report = audit_repo_slice(args.repo_root, min_sources=args.min_sources)
    except (NotationContractError, OSError) as exc:
        _LOGGER.error("constraint-operator guard cannot run: %s", exc)
        return 2
    for finding in report.findings:
        _LOGGER.warning(
            "%s:%d [%s] %s", finding.path, finding.line, finding.rule_id, finding.message
        )
    _LOGGER.info(
        "constraint-operator guard: %d finding(s), %d pinned deferral(s)",
        len(report.findings),
        len(report.deferred),
    )
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
