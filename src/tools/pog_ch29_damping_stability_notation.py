"""Damping/stability notation contract for PoG Ch. 29 (Refs #5597, pog-c F3).

NOTATION.md reserves uppercase ``G(x)`` for the control-affine input map (:586)
and ``C(q, q-dot)`` for the Coriolis matrix (:212). Ch. 29's linear perturbation
model once reused both -- ``G`` for the gyroscopic matrix and ``C`` for the
damping matrix -- while the same chapter writes ``C`` for Coriolis in the
equation of motion and ``G(x)`` for the input map twice. The chapter now writes
``M xi'' + (Gamma + D) xi' + K xi = 0`` and declares the four symbols plus ``xi``
versus the full state ``x`` in one paragraph. This guard locks that declaration
and fails closed when the drift returns; ``AuditReport.passed`` is derived, so no
caller can hand in a verdict.

NOTATION.md is not edited here: it is pinned under signed claim-audit routes in
``data/trust/claim_audit_inventory.json``, so ``Gamma`` stays chapter-local. The
book-wide glyph rules live in ``data/agent/symbol_registry.json`` (held PR #6012).

    python -m src.tools.pog_ch29_damping_stability_notation [--repo-root PATH]
"""

from __future__ import annotations

import argparse
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from src.tools.pog_ch10_ch24_27_notation import (
    MathSpan,
    NotationContractError,
    NotationFinding,
    extract_math_spans,
    verify_notation_md_reservations,
)

QUARTO_DIR: Final[str] = "articles/The_Physics_of_Golf/quarto"
CHAPTER_SCOPE: Final[str] = "ch29"
#: Heading that opens the block this guard judges; re-located by symbol, not line.
STABILITY_HEADING: Final[str] = "### Damping and Stability"
#: A block shorter than this means the heading moved or the model was deleted.
MIN_BLOCK_LINES: Final[int] = 12
_SNIPPET_CHARS: Final[int] = 160

#: Optional brace close and ``\\left`` between a letter and its argument list.
_CALL: Final[str] = r"\}*\s*(?:\\left\s*)?\("

#: Standalone glyphs in a math span; a called form ``G(x)`` / ``C(q, ...)`` is the
#: reserved NOTATION.md meaning and is exempt.
_SPAN_RULES: Final[tuple[tuple[str, re.Pattern[str], str], ...]] = (
    (
        "pog-ch29-gyroscopic-g",
        re.compile(rf"(?<![A-Za-z_\\])G(?!\s*{_CALL})"),
        "the gyroscopic matrix is Gamma; G is reserved for the input map",
    ),
    (
        "pog-ch29-damping-c",
        re.compile(rf"(?<![A-Za-z_\\])C(?!\s*{_CALL})"),
        "the perturbation damping is D; C is the Coriolis matrix C(q, q-dot)",
    ),
)

#: Every claim the declaration paragraph must state: (rule_id, symbol, meaning).
#: Symbols are case-sensitive (lowercase ``g`` is gravity); meaning prose is not.
DECLARATION_CLAIMS: Final[tuple[tuple[str, str, str], ...]] = (
    (
        "pog-ch29-declaration-gyroscopic-gamma",
        r"\\boldsymbol\s*\{?\s*\\Gamma",
        "gyroscopic matrix",
    ),
    ("pog-ch29-declaration-damping-d", r"\\mathbf\s*\{?\s*D", "damping matrix"),
    ("pog-ch29-declaration-input-map-g", rf"G{_CALL}\s*x", "input map"),
    ("pog-ch29-declaration-coriolis-c", rf"C{_CALL}\s*q", "Coriolis"),
    (
        "pog-ch29-declaration-perturbation-xi",
        r"\\boldsymbol\s*\{?\s*\\xi",
        r"not the full state|perturbation displacement",
    ),
)
#: The paragraph naming the gyroscopic matrix is the declaration this guard owns.
_DECLARATION_MARKER: Final[re.Pattern[str]] = re.compile(r"gyroscopic matrix", re.IGNORECASE)


@dataclass(frozen=True)
class AuditReport:
    """Immutable verdict whose ``passed`` is derived, so it cannot be forged (ENS-01)."""

    findings: tuple[NotationFinding, ...]

    def __post_init__(self) -> None:
        """Reject a non-tuple, out-of-scope or unordered finding list."""
        if not isinstance(self.findings, tuple) or not all(
            isinstance(finding, NotationFinding) for finding in self.findings
        ):
            raise NotationContractError("AuditReport findings must be a tuple of NotationFinding")
        for finding in self.findings:
            if not finding.rule_id.startswith("pog-ch29-") or not finding.path:
                raise NotationContractError(f"AuditReport carries {finding.rule_id!r} for no path")
            if (
                isinstance(finding.line, bool)
                or not isinstance(finding.line, int)
                or finding.line < 1
            ):
                raise NotationContractError(
                    f"AuditReport line must be positive, got {finding.line!r}"
                )
        order = [(f.path, f.line, f.rule_id) for f in self.findings]
        if order != sorted(order):
            raise NotationContractError("AuditReport findings are not sorted deterministically")

    @property
    def passed(self) -> bool:
        """True exactly when the scan measured no finding."""
        return not self.findings


def _require(condition: bool, message: str) -> None:
    """Raise ``NotationContractError(message)`` when ``condition`` is false."""
    if not condition:
        raise NotationContractError(message)


def _stability_block(text: str) -> tuple[int, tuple[str, ...]]:
    """Return (1-based heading line, body lines) of the ``Damping and Stability`` block."""
    _require(isinstance(text, str), f"text must be a str, got {type(text).__name__}")
    lines = text.splitlines()
    starts = [index for index, line in enumerate(lines) if line.strip() == STABILITY_HEADING]
    _require(len(starts) <= 1, f"Ch. 29 must carry at most one {STABILITY_HEADING!r} heading")
    _require(bool(starts), f"Ch. 29 lost its {STABILITY_HEADING!r} heading; re-locate the model")
    body: list[str] = []
    for line in lines[starts[0] + 1 :]:
        if line.startswith(("## ", "### ")):
            break
        body.append(line)
    _require(
        len(body) >= MIN_BLOCK_LINES,
        f"the {STABILITY_HEADING!r} block holds {len(body)} lines; scan would be vacuous",
    )
    return starts[0] + 1, tuple(body)


def _declaration(lines: Sequence[str], start_line: int) -> tuple[int, str]:
    """Return (line, text) of the first blank-delimited paragraph naming the gyroscopic matrix."""
    buffer: list[str] = []
    first = 0
    for offset, line in enumerate([*lines, ""]):
        if line.strip():
            first = first or start_line + offset
            buffer.append(line)
            continue
        if buffer and _DECLARATION_MARKER.search("\n".join(buffer)):
            return first, "\n".join(buffer)
        buffer, first = [], 0
    return start_line, ""


def _missing_claims(paragraph: str) -> list[tuple[str, str]]:
    """Return (rule_id, meaning) for every symbol not bound to its meaning.

    The meaning must follow the math span holding the symbol, within the same
    clause and before the next math span, so swapped pairs do not pass.
    """
    return [
        (rule_id, meaning)
        for rule_id, symbol, meaning in DECLARATION_CLAIMS
        if not re.search(rf"(?:{symbol})[^$]*\$[^$;.,]*?(?i:{meaning})", paragraph)
    ]


def verify_declaration(block_text: str) -> tuple[str, ...]:
    """Return the claim ids the block states, in ``DECLARATION_CLAIMS`` order."""
    _require(
        isinstance(block_text, str), f"block_text must be a str, got {type(block_text).__name__}"
    )
    _line, paragraph = _declaration(block_text.splitlines(), 1)
    unstated = {rule_id for rule_id, _meaning in _missing_claims(paragraph)}
    return tuple(rule_id for rule_id, _s, _m in DECLARATION_CLAIMS if rule_id not in unstated)


def _declaration_findings(
    path: str, start_line: int, lines: Sequence[str]
) -> list[NotationFinding]:
    """Report each declaration claim the block fails to state."""
    line, paragraph = _declaration(lines, start_line)
    snippet = paragraph.strip()[:_SNIPPET_CHARS] or "<no declaration paragraph>"
    return [
        NotationFinding(
            path, line, rule_id, snippet, f"the ch29 note must bind its symbol to {meaning!r}"
        )
        for rule_id, meaning in _missing_claims(paragraph)
    ]


def _span_findings(path: str, block_text: str, start_line: int) -> list[NotationFinding]:
    """Report a gyroscopic ``G`` or a damping ``C`` inside the block's math spans."""
    findings: list[NotationFinding] = []
    reported: set[tuple[int, str]] = set()
    span: MathSpan
    for span in extract_math_spans(block_text):
        line = start_line + span.line - 1
        for rule_id, pattern, message in _SPAN_RULES:
            if not pattern.search(span.content) or (line, rule_id) in reported:
                continue
            reported.add((line, rule_id))
            snippet = span.content.strip()[:_SNIPPET_CHARS]
            findings.append(NotationFinding(path, line, rule_id, snippet, message))
    return findings


def audit_chapter_text(chapter_name: str, text: str) -> tuple[NotationFinding, ...]:
    """Audit one Ch. 29 source for the perturbation-notation contract."""
    _require(isinstance(chapter_name, str), "chapter_name must be a str")
    _require(
        bool(re.match(rf"^{CHAPTER_SCOPE}(?:_|$|\b)", Path(chapter_name).stem)),
        f"this guard scans {CHAPTER_SCOPE!r} only, got {chapter_name!r}",
    )
    _require(isinstance(text, str), f"text must be a str, got {type(text).__name__}")
    _require(bool(text.strip()), "text must be non-empty")
    start_line, lines = _stability_block(text)
    findings = _span_findings(chapter_name, "\n".join(lines), start_line)
    findings.extend(_declaration_findings(chapter_name, start_line, lines))
    return tuple(sorted(findings, key=lambda f: (f.path, f.line, f.rule_id)))


def audit_repo_slice(repo_root: Path) -> AuditReport:
    """Audit the single Ch. 29 source below ``repo_root``; never writes."""
    _require(
        isinstance(repo_root, Path), f"repo_root must be a Path, got {type(repo_root).__name__}"
    )
    _require(repo_root.is_dir(), f"repo_root is not a directory: {repo_root}")
    root = repo_root.resolve()
    verify_notation_md_reservations(root / "NOTATION.md")
    matches = sorted((root / QUARTO_DIR).glob(f"{CHAPTER_SCOPE}_*.qmd"))
    _require(
        len(matches) == 1, f"expected exactly one {CHAPTER_SCOPE} source, found {len(matches)}"
    )
    try:
        text = matches[0].read_text(encoding="utf-8", errors="strict")
    except (OSError, UnicodeDecodeError) as exc:
        raise NotationContractError(f"unreadable Ch. 29 source {matches[0]}: {exc}") from exc
    relative = matches[0].resolve().relative_to(root).as_posix()
    return AuditReport(findings=audit_chapter_text(relative, text))


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point: 0 clean, 1 drift or a missing claim, 2 contract error."""
    parser = argparse.ArgumentParser(description="Audit PoG Ch. 29 perturbation notation.")
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    args = parser.parse_args(argv)
    try:
        return 0 if audit_repo_slice(args.repo_root).passed else 1
    except NotationContractError:
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
