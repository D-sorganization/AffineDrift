"""Free-moment (contact couple) contract for The Physics of Golf (Refs #5597, pog-b F5).

A contact patch delivers a force *and* a couple no point force reproduces. The book names
that free moment three ways and declares none: Ch. 14 adds it to the angular-momentum
balance as ``\\mu_k``, which is the kinetic friction coefficient in Ch. 29/32; Ch. 15 writes
``M_{C,z}``; Ch. 18 writes ``T_{\\rm free}``. NOTATION.md has no free-moment row and
``data/agent/symbol_registry.json`` no entry, so nothing lints it -- criterion 3 of #5597.

Harmonising the chapters is not an implementation-lane edit: every path above is pinned by a
signed review route in ``data/trust/claim_audit_inventory.json``, so changing one byte marks
that route stale and ``regenerate_claim_audit_evidence`` refuses to refresh it. This guard
therefore measures the collision instead of the prose: the eight measured lines are pinned to
their exact digests, any other alias is a finding, ``M_{\\rm free}`` is reserved for this
object alone, Ch. 32 keeps the friction meaning of ``\\mu_k``, and
``FREE_MOMENT_DECLARATION_PIN_SHA256`` pins the signed NOTATION.md bytes the H guard pins too.
While NOTATION.md matches that digest the declaration is ``pending`` and the pins are honoured;
once the row lands the aliases become findings, so the rename cannot be skipped, and a
NOTATION.md that moves without it raises ``pog-free-moment-declaration-pin-expired`` -- as
``pog-deferral-expired`` does when a pinned line moves, changes or is silently fixed.

Spans come from the shared extractor, which closes a display block only on a lone ``$$``; the
pandoc form ``$$ {#eq-...}`` used by Ch. 15/18 leaves a block open and hides its tail, so
``_normalize_display_fences`` restores the pairing without moving a line number (measured:
``ch18:514`` and ``ch15:674`` are invisible without it). The book-wide glyph rules live in
``data/agent/symbol_registry.json`` (held PR #6012); nothing here reads or writes that registry.

    python -m src.tools.pog_free_moment_notation [--repo-root PATH]
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from src.tools.pog_ch10_ch24_27_notation import (
    DeferredDrift,
    MathSpan,
    NotationContractError,
    NotationFinding,
    extract_math_spans,
)
from src.tools.pog_chapter_local_h_notation import H_DECLARATION_PIN_SHA256

QUARTO_DIR: Final[str] = "articles/The_Physics_of_Golf/quarto"
SECTION_HEADING: Final[str] = "### Physics of Golf Free-Moment Symbol"
CANONICAL_GLYPH: Final[str] = r"M_{\rm free}"
#: Any spelling of the canonical glyph, so a variant cannot dodge the reservation.
CANONICAL: Final[re.Pattern[str]] = re.compile(r"M_\{?\s*\\(?:rm|mathrm|text)\s*\{?\s*free\b")
#: Prose naming the object, searched around a canonical occurrence.
CUE: Final[re.Pattern[str]] = re.compile(r"free\s+moment|couple", re.IGNORECASE)
#: A ``\\mu`` glyph added to a cross product is a couple, not a friction coefficient.
_COUPLE_AS_MU: Final[re.Pattern[str]] = re.compile(r"\\times[^&\n]*[+-]\s*\\mu_")
#: The COP-residual moment Ch. 15 defines as the vertical free moment.
_COP_RESIDUAL: Final[re.Pattern[str]] = re.compile(r"M_\{C,[xyz]\}")
#: ``T_free`` occupies the ``T`` slot NOTATION.md locks elsewhere (``T_a`` is activation).
_T_SLOT: Final[re.Pattern[str]] = re.compile(
    r"T_\{?\s*\\(?:rm|mathrm|text)\s*\{?\s*free|T_\{?free\b"
)
#: The kinetic-friction meaning of ``\\mu_k`` that the rename must not consume.
_FRICTION_TERM: Final[re.Pattern[str]] = re.compile(r"\\mu_k\s*g_0")
_PINNED_SCOPES: Final[tuple[str, ...]] = ("ch14", "ch15", "ch18")
FRICTION_SCOPE: Final[str] = "ch32"
#: A shorter window cannot hold the sentence naming the object.
CUE_CONTEXT_LINES: Final[int] = 3
_SNIPPET_CHARS: Final[int] = 160
#: Paths this slice must never read or judge (standing holds owned elsewhere).
_HOLDS: Final[tuple[str, ...]] = ("_ch06bbb_forward_modal_shaft.qmd", "ch15_shaft_memory.qmd")
#: The signed NOTATION.md bytes, shared with the chapter-local H guard (Refs #5597).
FREE_MOMENT_DECLARATION_PIN_SHA256: Final[str] = H_DECLARATION_PIN_SHA256

_RULE_KEYS: Final[dict[str, str]] = {
    "couple": "pog-free-moment-couple-as-mu",
    "cop": "pog-free-moment-cop-residual-alias",
    "tension": "pog-free-moment-tension-slot-alias",
}
_ALIAS_RULES: Final[tuple[tuple[str, re.Pattern[str], str], ...]] = (
    (
        _RULE_KEYS["couple"],
        _COUPLE_AS_MU,
        "the couple is M_{\\rm free}; \\mu_k is the kinetic friction coefficient",
    ),
    (
        _RULE_KEYS["cop"],
        _COP_RESIDUAL,
        "the free moment is M_{\\rm free}; M_{C,z} reads as a moment about point C",
    ),
    (
        _RULE_KEYS["tension"],
        _T_SLOT,
        "the free moment is M_{\\rm free}; T_free collides with the locked T slot",
    ),
)
_CANONICAL_RULE: Final[tuple[str, str]] = (
    "pog-free-moment-canonical-undeclared",
    "M_{\\rm free} names the free moment only; state it near the glyph",
)
_PIN_REASON: Final[str] = "claim-audit re-sign required (data/trust/claim_audit_inventory.json)"
_CHAPTER_FILES: Final[dict[str, str]] = {
    "ch14": "ch14_complete_swing.qmd",
    "ch15": "ch15_ground_reaction_forces.qmd",
    "ch18": "ch18_inverse_dynamics_parallel.qmd",
}
#: Measured on ``origin/main`` at 39b6d954c: chapter, rule key, line, digest of each alias.
_ALIAS_PINS: Final[tuple[tuple[str, str, int, str], ...]] = (
    ("ch14", "couple", 176, "5183619353c432bb6c52ab312984c82f58d9eff4d540339b25ac64b5a46e79ed"),
    ("ch15", "cop", 87, "051bd3c9b9c7fc85601ddbe7dd20d1572c85e713a610c32b4947fe5d4b044973"),
    ("ch15", "cop", 92, "a86dbb61a206c18abc7096f0156b910fe3718bdd7e7295a46ccbd2cbe3c6a7ad"),
    ("ch15", "cop", 100, "191edff1590dcbda2d9dcf51519aef4608eaaa2767cdb45d7697a2b0434361a9"),
    ("ch15", "cop", 674, "d40ac16127cfedae6776afa441e103b5b08c1bd44f59f28cbc25862e9376816e"),
    ("ch18", "tension", 506, "8365ca64d593e423b809b741593265e3c9602005b025dce3264b6419d2746c6c"),
    ("ch18", "tension", 509, "e91094310b6ebd51e5ed0f37efce2931e43657330e2d005189132f74a090d184"),
    ("ch18", "tension", 514, "f553712a4d7e8055c735c443b6ef6b40715d28968afcbaa7d75c3cec359a1c4e"),
)
DEFERRED_PINS: Final[tuple[DeferredDrift, ...]] = tuple(
    DeferredDrift(f"{QUARTO_DIR}/{_CHAPTER_FILES[ch]}", _RULE_KEYS[rule], line, digest, _PIN_REASON)
    for ch, rule, line, digest in _ALIAS_PINS
)
#: Rows the NOTATION.md section must carry once it lands.
_DECLARATION_ROWS: Final[dict[str, re.Pattern[str]]] = {
    "canonical M_{\\rm free}": CANONICAL,
    r"retired \mu_k": re.compile(r"\\mu_k"),
    "retired M_{C,z}": _COP_RESIDUAL,
    "retired T_{\\rm free}": _T_SLOT,
}


class FreeMomentDeclarationPending(NotationContractError):
    """The NOTATION.md free-moment row is deferred against its signed digest pin."""


def _require(condition: bool, message: str) -> None:
    """Raise ``NotationContractError(message)`` when ``condition`` is false."""
    if not condition:
        raise NotationContractError(message)


def validate_source_line(value: object, *, name: str = "line", total: int | None = None) -> int:
    """Return ``value`` as a 1-based line number, rejecting bool, other types and 0."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise NotationContractError(
            f"{name} must be a whole line number, got {type(value).__name__}"
        )
    _require(value >= 1, f"{name} must be a 1-based line number, got {value}")
    if total is not None:
        _require(
            value <= validate_source_line(total, name="total"),
            f"{name} {value} is beyond the source",
        )
    return value


def validate_sha256_digest(value: object, *, name: str = "digest") -> str:
    """Return ``value`` lower-cased, rejecting anything that is not a 64-hex digest."""
    if not isinstance(value, str):
        raise NotationContractError(f"{name} must be a str, got {type(value).__name__}")
    normalized = value.strip().lower()
    if not len(normalized) == 64 or not all(c in "0123456789abcdef" for c in normalized):
        raise NotationContractError(f"{name} must be a 64-character hexadecimal SHA-256 digest")
    return normalized


def _sort_key(finding: NotationFinding) -> tuple[str, int, str]:
    """Return the deterministic (path, line, rule_id) ordering key (ENS-01)."""
    return finding.path, finding.line, finding.rule_id


@dataclass(frozen=True)
class AuditReport:
    """Immutable verdict; ``passed`` is derived from the findings, never supplied."""

    findings: tuple[NotationFinding, ...]
    deferred: tuple[NotationFinding, ...] = ()
    declaration: str = "pending"

    def __post_init__(self) -> None:
        """Reject a forged verdict, an out-of-scope entry or an undeclared deferral."""
        for field_name, bucket in (("findings", self.findings), ("deferred", self.deferred)):
            if not isinstance(bucket, tuple) or not all(
                isinstance(f, NotationFinding) for f in bucket
            ):
                raise NotationContractError(
                    f"AuditReport {field_name} must be a tuple of NotationFinding"
                )
            for finding in bucket:
                scoped = finding.rule_id.startswith(("pog-free-moment-", "pog-deferral-expired"))
                if not scoped or not finding.path:
                    raise NotationContractError(
                        f"AuditReport {field_name} entry {finding.rule_id!r} is not a pog-free-moment- rule"
                    )
                validate_source_line(finding.line)
            order = [_sort_key(f) for f in bucket]
            if order != sorted(order):
                raise NotationContractError(
                    f"AuditReport {field_name} are not sorted deterministically"
                )
        declared = {(pin.path, pin.line, pin.rule_id) for pin in DEFERRED_PINS}
        for finding in self.deferred:
            key = (finding.path, finding.line, finding.rule_id)
            _require(key in declared, f"AuditReport defers an undeclared finding: {key}")
        _require(
            self.declaration in {"declared", "pending"},
            f"AuditReport declaration must be declared or pending, got {self.declaration!r}",
        )

    @property
    def passed(self) -> bool:
        """True exactly when the scan measured no unresolved finding."""
        return not self.findings


def _validate_pin_table() -> None:
    """Refuse a malformed or duplicated pin table at import, not at scan time."""
    seen: set[tuple[str, int, str]] = set()
    for pin in DEFERRED_PINS:
        line = validate_source_line(pin.line, name=f"pin line of {pin.rule_id}")
        validate_sha256_digest(pin.line_sha256, name=f"pin digest at line {line}")
        _require(
            bool(pin.path.strip()) and bool(pin.reason.strip()), f"incomplete pin at line {line}"
        )
        _require(pin.rule_id in _RULE_KEYS.values(), f"pin {pin.rule_id} is not an alias rule")
        key = (pin.path, line, pin.rule_id)
        _require(key not in seen, f"duplicate deferral pin: {key}")
        seen.add(key)


_validate_pin_table()

_DISPLAY_ATTR: Final[re.Pattern[str]] = re.compile(r"^\s*\${2,}\s*\{[^{}]*\}\s*$")


def _normalize_display_fences(lines: Sequence[str]) -> list[str]:
    """Return ``lines`` with each ``$$ {#id}`` fence rewritten to ``$$``, index for index."""
    return ["$$" if _DISPLAY_ATTR.match(line) else line for line in lines]


def _math_spans(text: str) -> tuple[MathSpan, ...]:
    """Return the math spans of ``text`` with display fences paired exactly."""
    return extract_math_spans("\n".join(_normalize_display_fences(text.splitlines())) + "\n")


def _cue_window(lines: Sequence[str], line: int) -> str:
    """Return the source lines within ``CUE_CONTEXT_LINES`` of 1-based ``line``."""
    validate_source_line(line)
    low = max(0, line - 1 - CUE_CONTEXT_LINES)
    return "\n".join(lines[low : min(len(lines), line + CUE_CONTEXT_LINES)])


def audit_chapter_text(chapter_name: str, text: str) -> tuple[NotationFinding, ...]:
    """Report every free-moment alias of ``chapter_name`` and any uncued canonical use."""
    _require(
        isinstance(chapter_name, str),
        f"chapter_name must be a str, got {type(chapter_name).__name__}",
    )
    _require(isinstance(text, str), f"text must be a str, got {type(text).__name__}")
    _require(bool(text.strip()), "text must be non-empty")
    lines = text.splitlines()
    findings: dict[tuple[int, str], NotationFinding] = {}
    span: MathSpan
    for span in _math_spans(text):
        hits = [(rid, msg) for rid, rx, msg in _ALIAS_RULES if rx.search(span.content)]
        if CANONICAL.search(span.content) and not CUE.search(_cue_window(lines, span.line)):
            hits.append(_CANONICAL_RULE)
        for rule_id, message in hits:
            key = (span.line, rule_id)
            if key not in findings:
                snippet = lines[span.line - 1].strip()[:_SNIPPET_CHARS]
                findings[key] = NotationFinding(chapter_name, span.line, rule_id, snippet, message)
    return tuple(sorted(findings.values(), key=_sort_key))


def audit_friction_slot(chapter_name: str, text: str) -> tuple[NotationFinding, ...]:
    """Require Ch. 32 to keep ``\\mu_k`` as the kinetic friction coefficient."""
    if not Path(chapter_name).stem.startswith(f"{FRICTION_SCOPE}_"):
        return ()
    if any(_FRICTION_TERM.search(span.content) for span in _math_spans(text)):
        return ()
    lines = text.splitlines()
    anchor = next((i for i, line in enumerate(lines, start=1) if "friction" in line.lower()), 1)
    message = "mu_k stays the kinetic friction coefficient; free it by renaming the couple"
    return (
        NotationFinding(
            chapter_name,
            anchor,
            "pog-free-moment-friction-slot-missing",
            lines[anchor - 1].strip()[:_SNIPPET_CHARS],
            message,
        ),
    )


def render_free_moment_declaration_section() -> str:
    """Return the exact NOTATION.md section the re-review lane must paste."""
    return "\n".join(
        (
            SECTION_HEADING,
            "",
            "The couple a contact patch delivers beyond its resultant force is the **free",
            "moment**. One glyph is canonical; the three spellings measured in The Physics of",
            "Golf (Refs #5597, pog-b F5) are retired. `src/tools/pog_free_moment_notation.py`",
            "fails a chapter that reintroduces a retired form or reuses $M_{\\rm free}$ elsewhere.",
            "",
            "| Symbol | Meaning | Declared in | Rule |",
            "| ------ | ------- | ----------- | ---- |",
            "| **$M_{\\rm free}$** | free (couple) moment of a contact patch | all chapters | canonical |",
            "| **$M_{{\\rm free},z}$** | vertical component of the free moment | Ch. 15, Ch. 18 | canonical component |",
            "| $\\mu_k$ | couple at contact $k$ added to a moment balance | Ch. 14 | retired: use $M_{{\\rm free},k}$ |",
            "| $M_{C,z}$ | vertical free moment left at the centre of pressure | Ch. 15 | retired: use $M_{{\\rm free},z}$ |",
            "| $T_{\\rm free}$ | free moment in a wrench transport | Ch. 18 | retired: use $M_{\\rm free}$ |",
            "",
            "Lowercase $\\mu_k$ keeps its kinetic-friction meaning (Ch. 29, Ch. 32).",
            "",
        )
    )


def verify_notation_md_free_moment_declaration(
    notation_text: str, *, notation_sha256: str | None = None
) -> tuple[str, ...]:
    """Return the declared row labels, or raise for a pending or broken declaration.

    Raises:
        FreeMomentDeclarationPending: no section yet and ``notation_sha256`` equals the signed
            digest pin, so the eight chapter pins stay honoured.
        NotationContractError: no section and the pin is expired, a duplicated or empty
            section, or a row missing from the table.
    """
    _require(
        isinstance(notation_text, str),
        f"notation_text must be a str, got {type(notation_text).__name__}",
    )
    lines = notation_text.splitlines()
    starts = [i for i, line in enumerate(lines) if line.strip() == SECTION_HEADING]
    _require(len(starts) <= 1, f"NOTATION.md must carry at most one {SECTION_HEADING!r} heading")
    if not starts:
        if notation_sha256 == FREE_MOMENT_DECLARATION_PIN_SHA256:
            raise FreeMomentDeclarationPending(
                "NOTATION.md still matches the signed claim-audit digest; the free-moment row "
                "is pending the re-review lane (pog-free-moment-declaration-pending)"
            )
        raise NotationContractError(
            "pog-free-moment-declaration-pin-expired: NOTATION.md moved off digest "
            f"{FREE_MOMENT_DECLARATION_PIN_SHA256} without carrying {SECTION_HEADING!r}; paste "
            "render_free_moment_declaration_section() or re-pin with evidence"
        )
    body = "\n".join(
        line for line in lines[starts[0] + 1 :] if not line.startswith(("## ", "### "))
    )
    _require(bool(body.strip()), "the free-moment section of NOTATION.md is empty")
    missing = sorted(label for label, rx in _DECLARATION_ROWS.items() if not rx.search(body))
    _require(not missing, "the free-moment section is missing rows: " + ", ".join(missing))
    return tuple(sorted(_DECLARATION_ROWS))


def _read(path: Path) -> str:
    """Return the UTF-8 text of ``path``, turning an unreadable source into a contract error."""
    try:
        return path.read_text(encoding="utf-8", errors="strict")
    except (OSError, UnicodeDecodeError) as exc:
        raise NotationContractError(f"unreadable source {path}: {exc}") from exc


def _scoped_sources(root: Path) -> tuple[tuple[str, str], ...]:
    """Return (relative path, text) for every judged quarto source below ``root``."""
    quarto = root / QUARTO_DIR
    _require(quarto.is_dir(), f"missing chapter directory: {quarto}")
    files = [p for p in sorted(quarto.glob("*.qmd")) if not any(h in p.name for h in _HOLDS)]
    for scope in (*_PINNED_SCOPES, FRICTION_SCOPE):
        _require(
            any(p.name.startswith(f"{scope}_") for p in files),
            f"scoped chapter {scope} has no source under {quarto}; the guard would pass vacuously",
        )
    return tuple((p.resolve().relative_to(root).as_posix(), _read(p)) for p in files)


def _line_digest(root: Path, rel: str, line: int) -> str:
    """Return the digest of 1-based ``line`` of ``rel``, or ``""`` when it is gone."""
    try:
        source = _read(root / rel).splitlines()
    except NotationContractError:
        return ""
    return hashlib.sha256(source[line - 1].encode()).hexdigest() if line <= len(source) else ""


def _apply_pins(
    root: Path, findings: Sequence[NotationFinding]
) -> tuple[tuple[NotationFinding, ...], tuple[NotationFinding, ...]]:
    """Split ``findings`` into kept findings and digest-verified deferrals of pinned lines."""
    pins = {(pin.path, pin.line, pin.rule_id): pin for pin in DEFERRED_PINS}
    kept: list[NotationFinding] = []
    deferred: list[NotationFinding] = []
    matched: set[tuple[str, int, str]] = set()
    for finding in findings:
        key = (finding.path, finding.line, finding.rule_id)
        pin = pins.get(key)
        if pin is None:
            kept.append(finding)
        elif _line_digest(root, pin.path, pin.line) == pin.line_sha256:
            deferred.append(finding)
            matched.add(key)
    kept.extend(
        NotationFinding(
            pin.path,
            pin.line,
            "pog-deferral-expired",
            pin.line_sha256[:12],
            f"the deferred {pin.rule_id} drift moved, changed or was fixed ({pin.reason})",
        )
        for key, pin in pins.items()
        if key not in matched
    )
    return tuple(sorted(kept, key=_sort_key)), tuple(sorted(deferred, key=_sort_key))


def audit_repo_slice(repo_root: Path) -> AuditReport:
    """Audit every PoG quarto source below ``repo_root``; never writes."""
    _require(
        isinstance(repo_root, Path), f"repo_root must be a Path, got {type(repo_root).__name__}"
    )
    _require(repo_root.is_dir(), f"repo_root is not a directory: {repo_root}")
    root = repo_root.resolve()
    notation = root / "NOTATION.md"
    _require(notation.is_file(), f"missing reservation source: {notation}")
    raw = _read(notation)
    try:
        digest = hashlib.sha256(raw.encode()).hexdigest()
        verify_notation_md_free_moment_declaration(raw, notation_sha256=digest)
        declaration = "declared"
    except FreeMomentDeclarationPending:
        logging.info("NOTATION.md free-moment row pending its signed digest pin")
        declaration = "pending"
    findings: list[NotationFinding] = []
    for relative, body in _scoped_sources(root):
        name = Path(relative).name
        hits = (*audit_chapter_text(name, body), *audit_friction_slot(name, body))
        findings.extend(
            NotationFinding(relative, hit.line, hit.rule_id, hit.snippet, hit.message)
            for hit in hits
        )
    if declaration == "declared":
        return AuditReport(findings=tuple(sorted(findings, key=_sort_key)), declaration=declaration)
    kept, deferred = _apply_pins(root, findings)
    return AuditReport(findings=kept, deferred=deferred, declaration=declaration)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point: 0 clean, 1 alias drift or an expired pin, 2 contract error."""
    parser = argparse.ArgumentParser(description="Audit PoG free-moment notation.")
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    args = parser.parse_args(argv)
    try:
        return 0 if audit_repo_slice(args.repo_root).passed else 1
    except NotationContractError as exc:
        logging.error("%s", exc)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
