"""Chapter-local $H$ contract for The Physics of Golf (Refs #5597, pog-d F2).

Uppercase $H$ carries many chapter-local meanings across the book (inverse-mass
operator in Ch. 30b, curvature matrix in Ch. 31, Heaviside step and transfer
function in Ch. 26, hinge label in Ch. 2/3/10/30), and NOTATION.md only declared
the Ch. 6 / ADR-0062 ZVCF meaning. This module owns the declaration table
(``render_h_declaration_section``) and scans the Quarto chapters plus the
glossary for standalone $H$ math tokens: every occurrence must match a rule
declared for its chapter. It blocks a new $H$ only where no declared cue is
near; it cannot tell meanings apart inside a cue window.

The NOTATION.md section itself is a measured deferral, not an ignored gap:
NOTATION.md is pinned under signed claim-audit routes in
``data/trust/claim_audit_inventory.json``, so an implementation lane cannot ship
the documentation edit (``regenerate_claim_audit_evidence`` refuses with
"review is stale"). ``H_DECLARATION_PIN_SHA256`` pins the exact signed bytes;
while NOTATION.md still matches them the scan reports ``declaration="pending"``,
and the moment the file moves without carrying the section the guard raises
``pog-h-declaration-pin-expired``. The chapter-side enforcement is fully live
during the deferral.

It is deliberately standalone: the book-wide glyph rules live in
``data/agent/symbol_registry.json`` and are executed by
``scripts/check_notation.py`` (owned by the held PR #6012). Nothing here reads
or writes that registry, so the two lint lanes cannot collide.

    python -m src.tools.pog_chapter_local_h_notation [--repo-root PATH]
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

from src.tools.pog_ch10_ch24_27_notation import (
    MathSpan,
    NotationContractError,
    NotationFinding,
    extract_math_spans,
)

QUARTO_DIR: Final[str] = "articles/The_Physics_of_Golf/quarto"
#: Heading of the NOTATION.md section this guard owns.
H_SECTION_HEADING: Final[str] = "### Physics of Golf Chapter-Local H Symbols"
_SNIPPET_CHARS: Final[int] = 160

#: The calligraphic $\\mathcal{H}_M$ operator is NOTATION.md's canonical symbol;
#: it is excluded before classification so it never counts as a standalone H.
#: Matched against the characters immediately preceding the glyph.
CALLIGRAPHIC_BEFORE: Final[re.Pattern[str]] = re.compile(r"\\mathcal\s*\{?\s*$")
#: Cues are searched this many source lines each side of the occurrence.
CUE_CONTEXT_LINES: Final[int] = 3
#: A standalone $H$ glyph: not part of a command (Hubble), not the first letter of
#: a word (H2O, H_2O, HTML), and not a point-index subscript ($\bm f_H$,
#: $\tau_{H}$). Braced forms ($\hat{H}$, $\mathbf{H}_c$) and $H_C$ are judged.
STANDALONE_H: Final[re.Pattern[str]] = re.compile(r"(?<![A-Za-z_\\])H(?![A-Za-z0-9]|_\{?2\}?O)")
#: A braced group that is exactly the point index: ``_{H}``, ``_{\text{H}}``.
_BRACED_INDEX: Final[re.Pattern[str]] = re.compile(r"_\s*\{\s*(?:\\(?:text|mathrm)\s*\{\s*)?$")

#: Per-chapter declared rules: (meaning_id, cue regexes). A rule legitimizes an
#: occurrence when one of its cues matches the source lines around it. Chapters
#: absent here must contain no standalone H at all.
_LOCAL_H_RULES: Final[dict[str, tuple[tuple[str, tuple[str, ...]], ...]]] = {
    "ch02": (
        ("hinge-label", (r"hinge",)),
        ("constraint-tangent-map", (r"\\bm\s*\{?\s*H",)),
    ),
    "ch03": (("hinge-label", (r"hinge", r"\bpoint\b")),),
    "ch05": (("hamiltonian", (r"[Hh]amilton", r"H\s*=", r"\\partial_x\s*H")),),
    "ch06": (
        ("zvcf-acceleration-map", (r"H\s*\(", r"H\s*=", r"ZVCF")),
        ("input-direction-pair", (r"H_[12](?![A-Za-z0-9])",)),
    ),
    "ch09": (
        ("null-space-task-velocity-map", (r"J_yZ", r"H\\nu", r"H\^T", r"rank")),
        ("absolute-pose", (r"H_[LR](?![A-Za-z0-9])",)),
        ("angular-momentum", (r"H_C(?![A-Za-z0-9])",)),
    ),
    "ch09b": (("reduced-hessian", (r"H_L(?![A-Za-z0-9])",)),),
    "ch10": (("hinge-label", (r"hinge", r"_H(?![A-Za-z0-9])")),),
    "ch11": (("system-matrix", (r"\\exp\s*\(?\s*H|exp\(H", r"matrix\s+\$?H")),),
    "ch14": (("angular-momentum", (r"H_C(?![A-Za-z0-9])",)),),
    "ch15": (("zvcf-acceleration-map", (r"H\s*B", r"ZVCF")),),
    "ch18": (("absolute-pose", (r"H_[LR](?![A-Za-z0-9])",)),),
    "ch20": (
        ("frequency-response", (r"H\(\\omega", r"transmissib", r"approaches")),
        ("angular-momentum", (r"\\mathbf\s*\{?\s*H",)),
    ),
    "ch22": (("constraint-tangent-map", (r"\\partial\s*\{?\s*h", r"reduced", r"imposed")),),
    "ch23": (
        ("posture-cost", (r"posture", r"\\nabla\s*H", r"\\dot\s*H")),
        ("event-function", (r"impact-time", r"H_x", r"H_p", r"H_t")),
    ),
    "ch24": (("observation-matrix", (r"\\hat\s*\{?x", r"y_k")),),
    "ch26": (
        ("heaviside-step", (r"H\(t", r"unit step")),
        ("frequency-response", (r"H\(i\\omega", r"\\arg\s*H")),
        ("emg-impulse-response", (r"EMG", r"\\bm\s*\{?\s*H")),
    ),
    "ch30": (
        ("grip-label", (r"grip", r"_H(?![A-Za-z0-9])")),
        ("angular-momentum", (r"\\mathbf\s*\{?\s*H", r"H_[GO](?![A-Za-z0-9])")),
    ),
    "ch30b": (
        (
            "inverse-mass-operator",
            (
                r"M\^\{?-1",
                r"inverse[- ]m(a|s)s",
                r"\bsymmetric\b",
                r"mass-matrix",
                r"H_\{(11|21|22)\}",
            ),
        ),
    ),
    "ch31": (("launch-window-curvature", (r"curvature", r"\\Sigma", r"tr\(", r"ellipse")),),
    "glossary": (("zvcf-acceleration-map", (r"authority|a_0",)),),
}

#: Every meaning id used above must have a row in the NOTATION.md section,
#: matched against the section body (case-insensitive).
_MEANING_ROWS: Final[dict[str, str]] = {
    "absolute-pose": r"absolute pose transform",
    "angular-momentum": r"angular momentum",
    "constraint-tangent-map": r"constraint tangent map",
    "emg-impulse-response": r"EMG factor matrix",
    "event-function": r"impact-time event function",
    "frequency-response": r"frequency response",
    "grip-label": r"grip point label",
    "hamiltonian": r"Hamiltonian",
    "heaviside-step": r"Heaviside step",
    "hinge-label": r"hinge point label",
    "input-direction-pair": r"input direction pair",
    "inverse-mass-operator": r"inverse-mass operator",
    "launch-window-curvature": r"launch-window curvature matrix",
    "null-space-task-velocity-map": r"null-space task-velocity map",
    "observation-matrix": r"observation matrix",
    "posture-cost": r"posture cost",
    "reduced-hessian": r"reduced Hessian",
    "system-matrix": r"system matrix",
    "zvcf-acceleration-map": r"ZVCF acceleration map",
}

#: SHA-256 of the signed NOTATION.md bytes in data/trust/claim_audit_inventory.json
#: (measured 2026-12-24). While NOTATION.md still matches this digest the H
#: declaration counts as pending; a moved digest without the section is the hard
#: finding ``pog-h-declaration-pin-expired``, so the deferral cannot outlive the
#: next NOTATION.md edit and cannot rot silently.
H_DECLARATION_PIN_SHA256: Final[str] = (
    "60f18256a9d67e99c641b27409dd6d76345e575457b14f7d7edd8b21c533a8d9"
)


class HDeclarationPending(NotationContractError):
    """The NOTATION.md declaration is deferred against its signed digest pin."""


def _meaning_chapters() -> dict[str, list[str]]:
    """Return each meaning's sorted list of declaring chapters."""
    mapping: dict[str, list[str]] = {}
    for chapter, rules in _LOCAL_H_RULES.items():
        for meaning_id, _pats in rules:
            mapping.setdefault(meaning_id, []).append(chapter)
    return {meaning_id: sorted(chapters) for meaning_id, chapters in mapping.items()}


def render_h_declaration_section() -> str:
    """Return the exact NOTATION.md section the re-review lane must paste."""
    lines = [
        H_SECTION_HEADING,
        "",
        "Uppercase $H$ is not a single book-wide symbol. Each row declares one",
        "chapter-local $H$ meaning measured in the sources (Refs #5597, pog-d F2).",
        "`src/tools/pog_chapter_local_h_notation.py` fails when a standalone $H$",
        "appears outside these declarations; do not add a chapter-local $H$ without",
        "adding its row here.",
        "",
        "| Symbol | Meaning | Declared in | Rule |",
        "| ------ | ------- | ----------- | ---- |",
    ]
    for meaning_id in sorted(_MEANING_ROWS):
        chapters = ", ".join(_meaning_chapters().get(meaning_id, ()))
        display = _MEANING_ROWS[meaning_id]
        lines.append(f"| **$H$** | {display} | {chapters} | chapter-local, declared |")
    return "\n".join(lines) + "\n"


@dataclass(frozen=True)
class HContractReport:
    """Immutable scan verdict; ``passed`` is derived, never supplied (ENS-01)."""

    findings: tuple[NotationFinding, ...]
    declaration: str

    def __post_init__(self) -> None:
        """Reject a non-tuple or unordered finding list or a bogus declaration state."""
        if not isinstance(self.findings, tuple):
            raise NotationContractError("HContractReport findings must be a tuple")
        order = [(finding.path, finding.line, finding.rule_id) for finding in self.findings]
        if order != sorted(order):
            raise NotationContractError("HContractReport findings are not sorted deterministically")
        _require(
            self.declaration in {"declared", "pending"},
            f"HContractReport declaration must be declared or pending, got {self.declaration!r}",
        )

    @property
    def passed(self) -> bool:
        """True exactly when no undeclared occurrence was measured."""
        return not self.findings


def _sort_key(finding: NotationFinding) -> tuple[str, int, str]:
    """Return the deterministic (path, line, rule_id) ordering key (ENS-01)."""
    return finding.path, finding.line, finding.rule_id


def _require(condition: bool, message: str) -> None:
    """Raise ``NotationContractError(message)`` when ``condition`` is false."""
    if not condition:
        raise NotationContractError(message)


def _chapter_key(name: str) -> str:
    """Return the scope key of ``name`` (``ch30b``, ``glossary``, ``index``)."""
    stem = Path(name).stem
    if stem in ("glossary", "index"):
        return stem
    match = re.match(r"^(ch\d+[a-z]?)(?:_|$)", stem)
    if match is None:
        raise NotationContractError(f"unexpected source file name in scan scope: {name}")
    return match.group(1)


def _occurrences(text: str) -> Iterator[tuple[MathSpan, int]]:
    """Yield (span, token index) for every standalone H math token of ``text``."""
    span: MathSpan
    for span in extract_math_spans(text):
        for match in STANDALONE_H.finditer(span.content):
            before = span.content[max(0, match.start() - 12) : match.start()]
            index = _BRACED_INDEX.search(before) and span.content[match.end() :].startswith("}")
            if index or CALLIGRAPHIC_BEFORE.search(before):
                continue
            yield span, match.start()


def audit_h_spans(chapter_name: str, text: str) -> tuple[NotationFinding, ...]:
    """Report standalone H tokens with no chapter cue within ``CUE_CONTEXT_LINES``."""
    chapter = _chapter_key(chapter_name)
    rules = _LOCAL_H_RULES.get(chapter, ())
    compiled = [(meaning_id, tuple(re.compile(pat) for pat in pats)) for meaning_id, pats in rules]
    lines = text.splitlines()
    findings: list[NotationFinding] = []
    reported: set[tuple[int, str]] = set()
    for span, _index in _occurrences(text):
        low = max(0, span.line - 1 - CUE_CONTEXT_LINES)
        high = min(len(lines), span.line + CUE_CONTEXT_LINES)
        cue_text = "\n".join(lines[low:high])
        if any(rx.search(cue_text) for _id, patterns in compiled for rx in patterns):
            continue
        key = (span.line, chapter)
        if key in reported:
            continue
        reported.add(key)
        findings.append(
            NotationFinding(
                chapter_name,
                span.line,
                "pog-chapter-local-h-undeclared",
                span.content.strip()[:_SNIPPET_CHARS],
                f"chapter {chapter} declares no NOTATION.md H meaning covering this occurrence",
            )
        )
    return tuple(sorted(findings, key=_sort_key))


def _section_body(notation_text: str) -> str | None:
    """Return the body of the H section, or None when the heading is absent."""
    lines = notation_text.splitlines()
    starts = [i for i, line in enumerate(lines) if line.strip() == H_SECTION_HEADING]
    _require(len(starts) <= 1, f"NOTATION.md must carry at most one {H_SECTION_HEADING!r} heading")
    if not starts:
        return None
    body: list[str] = []
    for line in lines[starts[0] + 1 :]:
        if line.startswith("## ") or line.startswith("### "):
            break
        body.append(line)
    _require(bool("".join(body).strip()), "the H section of NOTATION.md is empty")
    return "\n".join(body)


def verify_notation_md_h_declaration(
    notation_text: str, *, notation_sha256: str | None = None
) -> tuple[str, ...]:
    """Return the declared meaning ids, or raise for pending/broken states.

    Raises:
        HDeclarationPending: no section yet, but ``notation_sha256`` equals the
            signed digest pin (the measured deferral is still intact).
        NotationContractError: no section and the pin is expired, a malformed or
            duplicated section, or rows missing for used meanings.
    """
    body = _section_body(notation_text)
    if body is None:
        if notation_sha256 == H_DECLARATION_PIN_SHA256:
            raise HDeclarationPending(
                "NOTATION.md still matches the signed claim-audit digest; the H "
                "section is pending the re-review lane (pog-h-declaration-pending)"
            )
        raise NotationContractError(
            "pog-h-declaration-pin-expired: NOTATION.md moved off digest "
            f"{H_DECLARATION_PIN_SHA256} without carrying {H_SECTION_HEADING!r}; "
            "paste render_h_declaration_section() or re-pin with evidence"
        )
    used = {
        meaning_id
        for chapter_rules in _LOCAL_H_RULES.values()
        for meaning_id, _pats in chapter_rules
    }
    unknown = sorted(used - _MEANING_ROWS.keys())
    _require(not unknown, "rules reference undeclared meaning ids: " + ", ".join(unknown))
    missing = [
        meaning_id
        for meaning_id in sorted(used)
        if not re.search(_MEANING_ROWS[meaning_id], body, re.IGNORECASE)
    ]
    _require(not missing, "NOTATION.md H section is missing rows for: " + ", ".join(missing))
    return tuple(sorted(used))


#: Paths this slice must never read or judge (standing holds owned elsewhere).
_HOLDS: Final[tuple[str, ...]] = (
    "_ch06bbb_forward_modal_shaft.qmd",
    "ch15_shaft_memory.qmd",
)


def _source_files(root: Path) -> Iterator[tuple[str, str]]:
    """Yield (relative path, text) for every in-scope source below ``root``."""
    quarto = root / QUARTO_DIR
    _require(quarto.is_dir(), f"missing chapter directory: {quarto}")
    sources = sorted(quarto.glob("*.qmd"))
    _require(len(sources) >= 30, f"chapter scan is vacuous: only {len(sources)} sources found")
    for source in sources:
        relative = source.relative_to(root).as_posix()
        if any(hold in relative for hold in _HOLDS):
            continue
        yield relative, source.read_text(encoding="utf-8")


def audit_repo_slice(repo_root: Path) -> HContractReport:
    """Audit every quarto chapter and the glossary for undeclared standalone H."""
    _require(repo_root.is_dir(), f"repo_root is not a directory: {repo_root}")
    root = repo_root.resolve()
    notation_path = root / "NOTATION.md"
    _require(notation_path.is_file(), f"missing reservation source: {notation_path}")
    raw = notation_path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    try:
        verify_notation_md_h_declaration(raw.decode("utf-8"), notation_sha256=digest)
        declaration = "declared"
    except HDeclarationPending:
        logging.info("NOTATION.md H declaration pending its signed digest pin")
        declaration = "pending"
    findings: list[NotationFinding] = []
    for relative, body in _source_files(root):
        findings.extend(
            NotationFinding(
                relative,
                finding.line,
                finding.rule_id,
                finding.snippet,
                finding.message,
            )
            for finding in audit_h_spans(Path(relative).name, body)
        )
    return HContractReport(findings=tuple(sorted(findings, key=_sort_key)), declaration=declaration)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point: 0 clean, 1 undeclared H, 2 contract error."""
    parser = argparse.ArgumentParser(description="Audit chapter-local H symbols in PoG.")
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    args = parser.parse_args(argv)
    try:
        return 0 if audit_repo_slice(args.repo_root).passed else 1
    except NotationContractError:
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
