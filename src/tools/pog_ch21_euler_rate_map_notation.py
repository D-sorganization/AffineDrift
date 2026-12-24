"""Euler-angle rate-map guard for PoG Ch. 21 (Refs #5597, pog-c F2(c)).

Finding ``pog-c F2(c)`` measured the coordinate-rate map carrying a different glyph
in nearly every chapter. Ch. 23 wrote ``E(q)`` for the quaternion rate map the rest of
the book calls ``N(q)`` (#6232); Ch. 21 writes its Euler-angle rate map -- the map from
the three angle rates to the angular-velocity components -- as a bare ``E``, which is
also its mechanical-energy symbol, while Ch. 22 names the same kind of map ``J_omega``
(#6237). The rename cannot ship from an implementation lane: every Physics of Golf
source is bound to a signed claim-audit review in ``data/trust/claim_audit_inventory.json``,
and rewriting one marks the route stale until a reviewer records a new
``reviewed_on``/``review_commit``. This guard therefore measures the collision: the five
bare ``E`` lines stay byte-identical and are pinned, and a pin that moves, changes or is
fixed raises ``pog-deferral-expired`` so the re-review lane cannot land the rename
without retiring it.

    python -m src.tools.pog_ch21_euler_rate_map_notation [--repo-root PATH]
"""

from __future__ import annotations

import argparse
import hashlib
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
CHAPTER_SCOPE: Final[str] = "ch21"
SOURCE: Final[str] = f"{QUARTO_DIR}/ch21_spine_modeling.qmd"
#: Headings that open the two blocks in which ``E`` is the Euler-angle rate map.
RATE_MAP_HEADING: Final[str] = "### Euler Products Must Match the Stated Sequence"
MOMENTS_HEADING: Final[str] = "### Moments and Generalized Torques Transform Together"
#: A shorter Euler block means the heading moved or the derivation was deleted.
MIN_BLOCK_LINES: Final[int] = 12
MIN_MOMENTS_LINES: Final[int] = 4
_SNIPPET_CHARS: Final[int] = 160

#: A bare ``E`` glyph: not part of a longer command, not a subscripted ``E``.
_BARE_E: Final[re.Pattern[str]] = re.compile(r"(?<![A-Za-z_\\])E(?![A-Za-z0-9_])")
#: The energy symbol the chapter keeps, so a future rename cannot delete it. The
#: definition must start its math span, so a renamed glyph never satisfies it.
_ENERGY_DEF: Final[re.Pattern[str]] = re.compile(r"(?:^|\$)E=\\tfrac12I\\dot\\theta\^2")
_ENERGY_RATE: Final[re.Pattern[str]] = re.compile(r"(?<![A-Za-z_\\])\\dot E=")


@dataclass(frozen=True)
class DeferredDrift:
    """A measured drift a later slice owns, anchored to one exact source line."""

    path: str
    rule_id: str
    line: int
    line_sha256: str
    reason: str


#: Measured on ``origin/main`` at a77c562309ee: (line, digest) of each source line in
#: Ch. 21 that writes the Euler-angle rate map as a bare ``E``. Each pin is re-verified
#: on every scan: any other match is a finding, and a fixed, moved or edited line
#: raises ``pog-deferral-expired``.
_PINNED_LINES: Final[tuple[tuple[int, str], ...]] = (
    (198, "531629b594ad1fabaeac3216fe8d92bbecff0b68fb8400f089451248fb4556be"),
    (200, "e7b19c9e2ddb22537afdd3e9506ef4091d9fd8aefbdf08d717f1af6d3b67afaa"),
    (209, "917a86862e43c24db5a00016b6628391981637e25bad9ed4ea9e417b28b0ce2c"),
    (210, "62cafcf264ee7d5fdafcf68edeb0f53ec305e81ccc509ab9715b72cef0e6fd53"),
    (214, "92b9e9e5c05e6fb9a50a4ea3727b6f4c0e745c788f238e649a4fb95a2152877b"),
)
_PIN_REASON: Final[str] = (
    "claim-audit review re-sign required (data/trust/claim_audit_inventory.json)"
)
DEFERRED_PINS: Final[tuple[DeferredDrift, ...]] = tuple(
    DeferredDrift(SOURCE, "pog-ch21-rate-map-bare-e", line, digest, _PIN_REASON)
    for line, digest in _PINNED_LINES
)


@dataclass(frozen=True)
class AuditReport:
    """Immutable verdict whose ``passed`` is derived, so it cannot be forged (ENS-01)."""

    findings: tuple[NotationFinding, ...]
    deferred: tuple[NotationFinding, ...] = ()

    def __post_init__(self) -> None:
        """Reject a forged verdict, an unordered list or an undeclared deferral."""
        for field_name, bucket in (("findings", self.findings), ("deferred", self.deferred)):
            if not isinstance(bucket, tuple) or not all(
                isinstance(finding, NotationFinding) for finding in bucket
            ):
                raise NotationContractError(
                    f"AuditReport {field_name} must be a tuple of NotationFinding"
                )
            for finding in bucket:
                scoped = finding.rule_id.startswith(("pog-ch21-", "pog-deferral-expired"))
                if not scoped or not finding.path:
                    raise NotationContractError(
                        f"AuditReport {field_name} entry {finding.rule_id!r} is not a"
                        f" pog-ch21- rule for a path"
                    )
                if (
                    isinstance(finding.line, bool)
                    or not isinstance(finding.line, int)
                    or finding.line < 1
                ):
                    raise NotationContractError(
                        f"AuditReport line must be positive, got {finding.line!r}"
                    )
            order = [(f.path, f.line, f.rule_id) for f in bucket]
            if order != sorted(order):
                raise NotationContractError(
                    f"AuditReport {field_name} are not sorted deterministically"
                )
        declared = {(pin.path, pin.line, pin.rule_id) for pin in DEFERRED_PINS}
        for finding in self.deferred:
            if (finding.path, finding.line, finding.rule_id) not in declared:
                raise NotationContractError(
                    "AuditReport defers an undeclared finding: "
                    f"{finding.path}:{finding.line} {finding.rule_id}"
                )

    @property
    def passed(self) -> bool:
        """True exactly when the scan measured no finding."""
        return not self.findings


def _require(condition: bool, message: str) -> None:
    """Raise ``NotationContractError(message)`` when ``condition`` is false."""
    if not condition:
        raise NotationContractError(message)


def _heading_lines(lines: Sequence[str], heading: str) -> list[int]:
    """Return every 0-based index whose stripped text equals ``heading``."""
    return [index for index, line in enumerate(lines) if line.strip() == heading]


def _rate_map_blocks(text: str) -> tuple[tuple[str, str], tuple[str, ...]]:
    """Return ((headings), body lines) of the two blocks that write the rate map.

    The body is the contiguous slice from just after the Euler heading to the end of
    the moments block, so a span's line index maps onto a source line one-for-one.
    """
    _require(isinstance(text, str), f"text must be a str, got {type(text).__name__}")
    _require(bool(text.strip()), "text must be non-empty")
    lines = text.splitlines()
    rate_starts = _heading_lines(lines, RATE_MAP_HEADING)
    moment_starts = _heading_lines(lines, MOMENTS_HEADING)
    _require(
        len(rate_starts) <= 1 and len(moment_starts) <= 1,
        f"Ch. 21 must carry at most one of each rate-map heading, found"
        f" {len(rate_starts)} {RATE_MAP_HEADING!r} and {len(moment_starts)} {MOMENTS_HEADING!r}",
    )
    _require(
        bool(rate_starts),
        f"Ch. 21 lost its {RATE_MAP_HEADING!r} heading; re-locate the derivation",
    )
    euler_lines = (moment_starts[0] if moment_starts else len(lines)) - rate_starts[0] - 1
    _require(
        euler_lines >= MIN_BLOCK_LINES,
        f"{RATE_MAP_HEADING!r} holds {euler_lines} lines; the scan would be vacuous",
    )
    _require(bool(moment_starts), f"Ch. 21 lost its moments heading {MOMENTS_HEADING!r}")
    moment_start = moment_starts[0]
    following = [
        index
        for index, line in enumerate(lines[moment_start + 1 :], start=moment_start + 1)
        if line.startswith(("## ", "### "))
    ]
    stop = following[0] if following else len(lines)
    moments_lines = stop - moment_start - 1
    _require(
        moments_lines >= MIN_MOMENTS_LINES,
        f"{MOMENTS_HEADING!r} holds {moments_lines} lines; the scan would be vacuous",
    )
    return (RATE_MAP_HEADING, MOMENTS_HEADING), tuple(lines[rate_starts[0] + 1 : stop])


def _span_findings(path: str, block_text: str, start_line: int) -> list[NotationFinding]:
    """Report a bare ``E`` glyph where the Euler-angle rate map belongs."""
    findings: list[NotationFinding] = []
    reported: set[int] = set()
    span: MathSpan
    for span in extract_math_spans(block_text):
        if not _BARE_E.search(span.content):
            continue
        line = start_line + span.line - 1
        if line in reported:
            continue
        reported.add(line)
        findings.append(
            NotationFinding(
                path,
                line,
                "pog-ch21-rate-map-bare-e",
                span.content.strip()[:_SNIPPET_CHARS],
                "the Euler-angle rate map is J_omega; bare E is the mechanical energy",
            )
        )
    return findings


def _energy_findings(path: str, text: str, lines: Sequence[str]) -> list[NotationFinding]:
    """Report a chapter that stopped naming mechanical energy with a bare ``E``."""
    if _ENERGY_DEF.search(text) and _ENERGY_RATE.search(text):
        return []
    anchor = next(
        (index for index, line in enumerate(lines, start=1) if "mechanical energy" in line),
        1,
    )
    return [
        NotationFinding(
            path,
            anchor,
            "pog-ch21-energy-naming-missing",
            lines[anchor - 1].strip()[:_SNIPPET_CHARS] if anchor <= len(lines) else "",
            "mechanical energy stays bare E (E=I theta-dot^2/2+U, E-dot=...); do not rename it",
        )
    ]


def audit_chapter_text(chapter_name: str, text: str) -> tuple[NotationFinding, ...]:
    """Return every measured Ch. 21 drift, deferrals included."""
    _require(isinstance(chapter_name, str), "chapter_name must be a str")
    _require(
        bool(re.match(rf"^{CHAPTER_SCOPE}(?:_|$|\b)", Path(chapter_name).stem)),
        f"this guard scans {CHAPTER_SCOPE!r} only, got {chapter_name!r}",
    )
    _require(isinstance(text, str), f"text must be a str, got {type(text).__name__}")
    _require(bool(text.strip()), "text must be non-empty")
    lines = text.splitlines()
    _headings, block = _rate_map_blocks(text)
    start_line = _heading_lines(lines, RATE_MAP_HEADING)[0] + 2
    findings = _span_findings(chapter_name, "\n".join(block), start_line)
    findings.extend(_energy_findings(chapter_name, text, lines))
    return tuple(sorted(findings, key=lambda f: (f.path, f.line, f.rule_id)))


def _line_digest(path: Path, line: int) -> str:
    """Return the SHA-256 of 1-based ``line`` of ``path``, or ``""`` when absent."""
    try:
        source = path.read_text(encoding="utf-8", errors="strict").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        raise NotationContractError(f"unreadable source {path}: {exc}") from exc
    return hashlib.sha256(source[line - 1].encode()).hexdigest() if line <= len(source) else ""


def _defer(
    root: Path, findings: Sequence[NotationFinding]
) -> tuple[tuple[NotationFinding, ...], tuple[NotationFinding, ...]]:
    """Split ``findings`` into kept and deferred, and expire any pin that moved."""
    pins = {(pin.path, pin.line, pin.rule_id): pin for pin in DEFERRED_PINS}
    kept: list[NotationFinding] = []
    deferred: list[NotationFinding] = []
    matched: set[tuple[str, int, str]] = set()
    for finding in findings:
        key = (finding.path, finding.line, finding.rule_id)
        pin = pins.get(key)
        if pin is not None and _line_digest(root / pin.path, pin.line) == pin.line_sha256:
            matched.add(key)
            deferred.append(finding)
            continue
        kept.append(finding)
    expired = [
        NotationFinding(
            pin.path,
            pin.line,
            "pog-deferral-expired",
            pin.line_sha256[:12],
            f"the deferred {pin.rule_id} drift moved, changed or was fixed ({pin.reason})",
        )
        for key, pin in pins.items()
        if key not in matched
    ]
    kept.extend(expired)
    return (
        tuple(sorted(kept, key=lambda f: (f.path, f.line, f.rule_id))),
        tuple(sorted(deferred, key=lambda f: (f.path, f.line, f.rule_id))),
    )


def audit_repo_slice(repo_root: Path) -> AuditReport:
    """Audit the single Ch. 21 source below ``repo_root``; never writes."""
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
        raise NotationContractError(f"unreadable Ch. 21 source {matches[0]}: {exc}") from exc
    relative = matches[0].resolve().relative_to(root).as_posix()
    findings, deferred = _defer(root, audit_chapter_text(relative, text))
    return AuditReport(findings=findings, deferred=deferred)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point: 0 clean, 1 drift or an expired pin, 2 contract error."""
    parser = argparse.ArgumentParser(description="Audit PoG Ch. 21 Euler-angle rate-map notation.")
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    args = parser.parse_args(argv)
    try:
        return 0 if audit_repo_slice(args.repo_root).passed else 1
    except NotationContractError:
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
