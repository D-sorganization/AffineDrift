"""Notation contract for PoG Ch. 10 and Ch. 24-27 (Refs #5597).

NOTATION.md reserves uppercase $G(x)$ for the control-affine input map and
lowercase $g(q)$ for the generalized gravity vector, and locks the Ch. 24-27
motor symbols to delay $d$ and activation time constant $T_a$
(NOTATION.md:203, 213, 519-526). Earlier revisions reintroduced the drift those
reservations forbid -- an equation of motion written $M\\ddot q + h + G = \\tau$,
a delivery map named $G$, a goal named $g$, a delay named $L$ -- so this module
scans the Ch. 10 and Ch. 24-27 math spans and fails closed.

It is deliberately standalone: the book-wide glyph rules live in
``data/agent/symbol_registry.json`` and are executed by
``scripts/check_notation.py`` (owned by PR #6012). Nothing here reads or writes
that registry, so the two lint lanes cannot collide.

    python -m src.tools.pog_ch10_ch24_27_notation [--repo-root PATH]
"""

from __future__ import annotations

import argparse
import hashlib
import math
import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Final

QUARTO_DIR: Final[str] = "articles/The_Physics_of_Golf/quarto"
SCOPED_CHAPTERS: Final[tuple[str, ...]] = ("ch10", "ch24", "ch25", "ch26", "ch27")
#: Paths this slice must never read or judge (standing holds owned elsewhere).
_HOLDS: Final[tuple[str, ...]] = (
    "_ch06bbb_forward_modal_shaft.qmd",
    "ch15_shaft_memory.qmd",
)
#: Ch. 24-25 prose qualifies a displayed convention by name a few lines before or
#: after it, so the episodic exemption for $0\\le\\gamma\\le1$ is searched over
#: that derivation block only, never over the whole chapter.
QUALIFICATION_LINES: Final[int] = 4
_SNIPPET_CHARS: Final[int] = 160


class NotationContractError(ValueError):
    """Raised when a notation-contract precondition, invariant or verdict fails."""


@dataclass(frozen=True)
class MathSpan:
    """One math region with the 1-based source line its content sits on."""

    line: int
    content: str


@dataclass(frozen=True)
class LintRule:
    """A chapter-scoped math-span rule.

    ``cue`` must also appear on the source line, which keeps a symbol that only
    looks like drift (the loss $\\mathcal L$, the gravity scalar $g$) unflagged.
    ``exempt`` suppresses the match when the derivation block states the
    qualifying condition the convention needs.
    """

    rule_id: str
    chapters: tuple[str, ...]
    pattern: re.Pattern[str]
    message: str
    cue: re.Pattern[str] | None = None
    exempt: re.Pattern[str] | None = None


@dataclass(frozen=True)
class NotationFinding:
    """One notation violation with its 1-based line and rule identity."""

    path: str
    line: int
    rule_id: str
    snippet: str
    message: str


@dataclass(frozen=True)
class DeferredDrift:
    """A measured violation a later slice owns, anchored to one exact source line."""

    path: str
    rule_id: str
    line: int
    line_sha256: str
    reason: str


@dataclass(frozen=True)
class AuditReport:
    """Immutable verdict: ``passed`` can never disagree with ``findings`` (ENS-01)."""

    passed: bool
    findings: tuple[NotationFinding, ...]
    deferred: tuple[NotationFinding, ...] = ()

    def __post_init__(self) -> None:
        """Reject a forged verdict, an unordered finding list or an undeclared deferral."""
        if self.passed != (len(self.findings) == 0):
            raise NotationContractError("AuditReport verdict disagrees with its findings")
        order = [_sort_key(finding) for finding in self.findings]
        if order != sorted(order):
            raise NotationContractError("AuditReport findings are not sorted deterministically")
        unused = {(pin.path, pin.line, pin.rule_id) for pin in DEFERRED_PINS}
        for finding in self.deferred:
            key = (finding.path, finding.line, finding.rule_id)
            if key not in unused:
                raise NotationContractError(
                    "AuditReport verdict defers an undeclared finding: "
                    f"{finding.path}:{finding.line} {finding.rule_id}"
                )
            unused.remove(key)


#: ch25_motor_learning.qmd overloads bare $g^\\star$ for the task goal, while
#: NOTATION.md:213 reserves lowercase $g$ for gravity. Fixing it changes the bytes
#: of a file pinned by data/trust/claim_audit_inventory.json, which expires that
#: route's signed review; clearing the expiry needs a claim-audit re-read that an
#: implementation lane must not sign. The pin covers one line number with one exact
#: content digest and is re-verified on every scan: any other match is a finding,
#: and a fixed, moved or edited line raises ``pog-deferral-expired``.
DEFERRED_PINS: Final[tuple[DeferredDrift, ...]] = (
    DeferredDrift(
        path=f"{QUARTO_DIR}/ch25_motor_learning.qmd",
        rule_id="pog-ch25-goal-g",
        line=215,
        line_sha256="cff73326631af12439aec49e3638753520249c39268fec9313bf1806ad602038",
        reason="claim-audit review re-sign required (data/trust/claim_audit_inventory.json)",
    ),
)

#: Matches an uppercase G used as an equation-of-motion *term* ($h+G=\\tau$),
#: written with or without spaces, while leaving the reserved input map $G(x)u$
#: untouched because a control vector follows the call.
_UPPER_G_GRAVITY: Final[str] = r"[-+]\s*G(?:\([^)]*\))?\s*&?\s*(?:=|[+,])"
_RELATIVE_STATE_G: Final[str] = (
    r"(?<![A-Za-z_\\])G\s*\(\s*(?:\\bm\{x\}|x|q)\s*_\{?\s*(?:\\(?:mathrm|text)\{)?rel"
)
_BARE_DELIVERY_G: Final[str] = r"(?<![A-Za-z_\\{])G(?![A-Za-z0-9_(\\}])"
_BARE_GOAL_G: Final[str] = r"(?<![A-Za-z_\\{])g\s*(?:\^\s*\{?\s*\\?star|\^\s*\*|\s*=)"
_DELAY_DRIFT: Final[str] = (
    r"\\tau_d(?![A-Za-z])"
    r"|(?<!\\mathcal\ )(?<![A-Za-z_\\{])(?:L|\\ell)\s*(?:=|<|\\le(?:q)?|\\ge)(?!\s*[th]\b)"
    r"|\\Delta\s*=(?!\s*(?:t|h)\b)"
)
_TD_REWARD_DRIFT: Final[str] = r"\\delta_[^$]*?\br_[kt]"
#: ``T_a`` is the activation time constant, so a ``\tau`` subscripted ``a`` is
#: drift: bare, braced, indexed (``\tau_{a,i}``) or upright
#: (``\tau_{\mathrm{a}}``). Another letter after the ``a`` makes it a different
#: word (``\tau_{ankle}``, ``\tau_{act}``, ``\tau_{ag}``), which is allowed.
_TAU_A_DRIFT: Final[str] = r"\\tau_(?:\{\s*)?(?:\\(?:mathrm|text)\s*\{\s*)?a(?![A-Za-z])"


def _spec(
    rule_id: str,
    chapters: tuple[str, ...],
    pattern: str,
    message: str,
    cue: str | None = None,
    exempt: str | None = None,
) -> LintRule:
    """Build a ``LintRule``, compiling its patterns once at import (INV-02)."""
    return LintRule(
        rule_id,
        chapters,
        re.compile(pattern),
        message,
        None if cue is None else re.compile(cue, re.IGNORECASE),
        None if exempt is None else re.compile(exempt, re.IGNORECASE),
    )


_CH2427: Final[tuple[str, ...]] = SCOPED_CHAPTERS[1:]
_CH2425: Final[tuple[str, ...]] = ("ch24", "ch25")

_RULES: Final[tuple[LintRule, ...]] = (
    _spec(
        "pog-ch10-upper-G-gravity",
        ("ch10",),
        _UPPER_G_GRAVITY,
        "generalized gravity is g(q); uppercase G is reserved for the input map G(x)",
    ),
    _spec(
        "pog-ch25-delivery-G",
        ("ch25",),
        _RELATIVE_STATE_G,
        "the swing delivery map is D(x, c) or Phi_del(x_rel), not G(x_rel)",
    ),
    _spec(
        "pog-ch25-delivery-G",
        ("ch25",),
        _BARE_DELIVERY_G,
        "a delivery map named by bare G collides with the reserved input map G(x)",
        r"deliver",
    ),
    _spec(
        "pog-ch25-goal-g",
        ("ch25",),
        _BARE_GOAL_G,
        "the goal state is x_goal or y_goal; lowercase g is reserved for gravity",
        r"goal|target|desired",
    ),
    _spec(
        "pog-ch24-27-delay-drift",
        _CH2427,
        _DELAY_DRIFT,
        "NOTATION.md:523 locks the sensorimotor delay to d",
        r"delay|latency|dead time|reaction|refractor",
    ),
    _spec(
        "pog-ch24-27-activation-tau-a",
        _CH2427,
        _TAU_A_DRIFT,
        "NOTATION.md:524 locks the activation time constant to T_a, not tau_a",
    ),
    _spec(
        "pog-ch24-25-td-reward-rk",
        _CH2425,
        _TD_REWARD_DRIFT,
        "the shared TD form rewards R_{t+1}, not r_k (NOTATION.md:526)",
    ),
    _spec(
        "pog-ch24-25-discount-le-one",
        _CH2425,
        r"\\gamma\s*(?:\\le(?:q)?|<=)\s*1(?![0-9])",
        "state the complete-episode condition wherever an unqualified gamma <= 1 is shown",
        None,
        r"episode|finite horizon|terminal value",
    ),
)

_FRONTMATTER_DELIM: Final[re.Pattern[str]] = re.compile(r"^(?:---|\.\.\.)$")
_FENCE_OPEN: Final[re.Pattern[str]] = re.compile(r"^(`{3,}|~{3,})")
_INLINE_MATH: Final[re.Pattern[str]] = re.compile(r"\$([^$\n]+)\$")
_DISPLAY_DELIM: Final[re.Pattern[str]] = re.compile(r"^\${2,}\s*$")
_MATH_ENV: Final[str] = r"(?:equation|align|gather|multline|eqnarray)\*?"
_ENV_BEGIN: Final[re.Pattern[str]] = re.compile(rf"\\begin\{{{_MATH_ENV}\}}")
_ENV_END: Final[re.Pattern[str]] = re.compile(rf"\\end\{{{_MATH_ENV}\}}")


def _require(condition: bool, message: str) -> None:
    """Raise ``NotationContractError(message)`` when ``condition`` is false."""
    if not condition:
        raise NotationContractError(message)


def _sort_key(finding: NotationFinding) -> tuple[str, int, str]:
    """Return the deterministic (path, line, rule_id) ordering key (ENS-01)."""
    return finding.path, finding.line, finding.rule_id


def _chapter_id(file_name: str) -> str:
    """Return the ``chNN`` scope key for ``file_name``, or ``""`` when unscoped."""
    match = re.match(r"^(ch\d+[a-z]?)", Path(file_name).stem)
    return match.group(1) if match else ""


def _mask_non_math(text: str) -> list[str]:
    """Blank YAML frontmatter and fenced code, preserving every line number (INV-01)."""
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
    _require(len(kept) == len(text.splitlines()), "INV-01 violated: masking changed the line count")
    return kept


def _spans_in(masked: Sequence[str]) -> Iterator[MathSpan]:
    """Yield each math span of already-masked ``masked`` lines."""
    in_display = in_environment = False
    for number, line in enumerate(masked, start=1):
        stripped = line.strip()
        if _DISPLAY_DELIM.match(stripped):
            in_display = not in_display
            continue
        if in_display:
            yield MathSpan(number, line)
            continue
        opener = _ENV_BEGIN.search(stripped)
        closer = _ENV_END.search(stripped)
        if in_environment:
            body = stripped[: closer.start()] if closer else stripped
            if body.strip():
                yield MathSpan(number, body)
            in_environment = closer is None
            continue
        if opener:
            body = stripped[opener.end() : closer.start()] if closer else stripped[opener.end() :]
            if body.strip():
                yield MathSpan(number, body)
            in_environment = closer is None
            continue
        for inline in _INLINE_MATH.finditer(line):
            yield MathSpan(number, inline.group(1))


def extract_math_spans(text: str) -> tuple[MathSpan, ...]:
    """Return every math span of ``text`` with its exact 1-based start line."""
    return tuple(_spans_in(_mask_non_math(text)))


def _check_finite_real(value: object, name: str) -> float:
    """Return ``value`` as a finite float, rejecting bool, other types, NaN and inf."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise NotationContractError(
            f"{name} must be a real int or float, got {type(value).__name__}"
        )
    coerced = float(value)
    if not math.isfinite(coerced):
        raise NotationContractError(f"{name} must be finite, got {value!r}")
    return coerced


def validate_discount_factor(gamma: object, *, episodic: bool = False) -> float:
    """Return $\\gamma$ as a float in [0, 1), widened to [0, 1] only when episodic."""
    _require(isinstance(episodic, bool), f"episodic must be bool, got {type(episodic).__name__}")
    value = _check_finite_real(gamma, "gamma")
    _require(
        0.0 <= value <= 1.0 if episodic else 0.0 <= value < 1.0,
        f"gamma must be in [0, 1{']' if episodic else ')'}, got {value!r}",
    )
    return value


def validate_time_param(value: object, *, name: str = "d", allow_zero: bool = False) -> float:
    """Return a delay or time constant as a float, strictly positive unless allowed."""
    _require(bool(name.strip()), "name must be a non-empty parameter name")
    _require(isinstance(allow_zero, bool), "allow_zero must be a bool")
    coerced = _check_finite_real(value, name)
    _require(
        coerced >= 0.0 if allow_zero else coerced > 0.0,
        f"{name} must be {'non-negative' if allow_zero else 'strictly positive'}, got {value!r}",
    )
    return coerced


def verify_notation_md_reservations(
    path: Path | None = None, *, raw_text: str | None = None
) -> None:
    """Fail unless NOTATION.md reserves both $G(x)$ (input map) and $g(q)$ (gravity)."""
    if raw_text is None:
        if path is None:
            raise NotationContractError("verify_notation_md_reservations needs a path or raw_text")
        _require(path.is_file(), f"missing reservation source: {path}")
        try:
            raw_text = path.read_text(encoding="utf-8", errors="strict")
        except (OSError, UnicodeDecodeError) as exc:
            raise NotationContractError(f"unreadable reservation source {path}: {exc}") from exc
    missing: list[str] = []
    if not re.search(r"\$G\(x\)\$", raw_text):
        missing.append("uppercase G(x)")
    elif not re.search(r"uppercase\s+G", raw_text, re.IGNORECASE):
        missing.append("the control-affine reservation for G(x)")
    if not re.search(r"\$g\(q\)\$", raw_text):
        missing.append("lowercase g(q)")
    elif not re.search(r"reserved for gravity", raw_text, re.IGNORECASE):
        missing.append("the gravity reservation for g(q)")
    _require(not missing, "NOTATION.md does not declare " + " and ".join(missing))


def _qualified(lines: Sequence[str], line: int, exemption: re.Pattern[str]) -> bool:
    """True when the derivation block around ``line`` states the qualifying condition."""
    low = max(0, line - 1 - QUALIFICATION_LINES)
    high = min(len(lines), line + QUALIFICATION_LINES)
    return any(exemption.search(text) for text in lines[low:high])


def audit_chapter_text(chapter_name: str, text: str) -> tuple[NotationFinding, ...]:
    """Scan ``text`` for scoped notation drift; only math spans are inspected."""
    chapter = _chapter_id(chapter_name)
    _require(bool(chapter), f"cannot derive a chapter scope from {chapter_name!r}")
    lines = _mask_non_math(text)
    findings: list[NotationFinding] = []
    reported: set[tuple[str, int, str]] = set()
    for span in _spans_in(lines):
        source = lines[span.line - 1]
        for rule in _RULES:
            if chapter not in rule.chapters or not rule.pattern.search(span.content):
                continue
            if rule.cue is not None and not rule.cue.search(source):
                continue
            if rule.exempt is not None and _qualified(lines, span.line, rule.exempt):
                continue
            key = (chapter_name, span.line, rule.rule_id)
            if key in reported:
                continue
            reported.add(key)
            findings.append(
                NotationFinding(
                    chapter_name,
                    span.line,
                    rule.rule_id,
                    source.strip()[:_SNIPPET_CHARS],
                    rule.message,
                )
            )
    return tuple(sorted(findings, key=_sort_key))


def _chapter_sources(root: Path) -> Iterator[tuple[str, str]]:
    """Yield (relative path, source text) for every scoped chapter below ``root``."""
    quarto = root / QUARTO_DIR
    _require(quarto.is_dir(), f"missing chapter directory: {quarto}")
    for scope in SCOPED_CHAPTERS:
        matches = sorted(quarto.glob(f"{scope}_*.qmd"))
        _require(
            bool(matches),
            f"scoped chapter {scope} has no source under {quarto}; the guard would pass vacuously",
        )
        for chapter in matches:
            relative = chapter.resolve().relative_to(root).as_posix()
            _require(
                not any(hold in relative for hold in _HOLDS),
                f"INV-03 violated: standing-hold path in scope: {relative}",
            )
            try:
                body = chapter.read_text(encoding="utf-8", errors="strict")
            except (OSError, UnicodeDecodeError) as exc:
                raise NotationContractError(f"unreadable chapter {relative}: {exc}") from exc
            yield relative, body


def _apply_pins(
    relative: str, body: str, hits: Sequence[NotationFinding]
) -> tuple[list[NotationFinding], list[NotationFinding]]:
    """Split the pins of ``relative`` into accepted deferrals and expiry findings."""
    lines = body.splitlines()
    accepted: list[NotationFinding] = []
    expired: list[NotationFinding] = []
    for pin in (pin for pin in DEFERRED_PINS if pin.path == relative):
        match = next(
            (
                hit
                for hit in hits
                if (hit.line, hit.rule_id) == (pin.line, pin.rule_id)
                and hashlib.sha256(lines[hit.line - 1].strip().encode()).hexdigest()
                == pin.line_sha256
            ),
            None,
        )
        if match is not None:
            accepted.append(match)
            continue
        expired.append(
            NotationFinding(
                relative,
                pin.line,
                "pog-deferral-expired",
                pin.reason,
                f"pinned deferral {pin.rule_id} no longer matches the source",
            )
        )
    return accepted, expired


def audit_repo_slice(repo_root: Path) -> AuditReport:
    """Audit the scoped Ch. 10 and Ch. 24-27 sources below ``repo_root``; never writes."""
    _require(repo_root.is_dir(), f"repo_root is not a directory: {repo_root}")
    root = repo_root.resolve()
    verify_notation_md_reservations(root / "NOTATION.md")
    findings: list[NotationFinding] = []
    deferred: list[NotationFinding] = []
    for relative, body in _chapter_sources(root):
        hits = tuple(
            replace(finding, path=relative)
            for finding in audit_chapter_text(Path(relative).name, body)
        )
        accepted, expired = _apply_pins(relative, body, hits)
        deferred.extend(accepted)
        findings.extend(finding for finding in hits if finding not in accepted)
        findings.extend(expired)
    ordered = tuple(sorted(findings, key=_sort_key))
    return AuditReport(
        passed=not ordered,
        findings=ordered,
        deferred=tuple(sorted(deferred, key=_sort_key)),
    )


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point: 0 clean, 1 unresolved drift, 2 contract error."""
    parser = argparse.ArgumentParser(description="Audit PoG Ch. 10 / Ch. 24-27 notation.")
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    args = parser.parse_args(argv)
    try:
        return 0 if audit_repo_slice(args.repo_root).passed else 1
    except NotationContractError:
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
