#!/usr/bin/env python3
"""Enforce NOTATION.md's reserved-glyph contract across content sources.

Issue #4582 found lowercase $g(x)$ used for the control-affine input map on the
home page (`index.qmd`), several textbook chapters, and 12 critique files, even
though `NOTATION.md:342-346` reserves lowercase $g$ for gravity and requires
uppercase $G(x)$ for the input map. This gate keeps the corpus matching that
rule, in the same baseline style as `check_terminology.py`.

Issue #5597 moved the rules out of this script: every banned pattern, its
message, and its suggested fix now come from the ``forbidden_patterns`` of the
reserved rows in `data/agent/symbol_registry.json`. The script is the engine,
the registry is the rulebook; the gate fails closed when the registry is
missing, malformed, or rule-free rather than passing vacuously.

A genuinely different symbol -- for example the inequality-constraint $g(x)$ in
an optimal-control barrier-function derivation, which has nothing to do with
the control-affine input map -- is permitted through the baseline rather than
rewritten, since rewriting it to $G(x)$ would misrepresent the math.

    python3 -m scripts.check_notation
    python3 -m scripts.check_notation --baseline config/notation-baseline.json
"""

from __future__ import annotations

import argparse
import functools
import json
import re
import sys
from pathlib import Path

from src.tools.notation_symbol_registry import (
    SYMBOL_REGISTRY_PATH,
    ForbiddenPattern,
    load_symbol_registry,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
SEARCH_ROOTS = ("articles", "books", "content", "critiques", "models", "pages", "resources")
ROOT_FILES = ("index.qmd",)
SUFFIXES = {".tex", ".qmd", ".md"}

# (compiled regex, the registry rule it came from)
Rule = tuple[re.Pattern[str], ForbiddenPattern]


def registry_rules(path: Path = SYMBOL_REGISTRY_PATH) -> tuple[ForbiddenPattern, ...]:
    """Return the lint rules declared by the symbol registry at ``path``.

    Raises:
        ValueError: The registry is unreadable, fails validation, or carries no
            ``forbidden_patterns`` (an empty rulebook would pass everything).
    """
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"symbol registry {path} is unreadable: {exc}") from exc
    rules = load_symbol_registry(text).forbidden_patterns()
    if not rules:
        raise ValueError(f"symbol registry {path} declares no forbidden_patterns")
    return rules


@functools.lru_cache(maxsize=8)
def _compiled(path: Path) -> tuple[Rule, ...]:
    """Compile the registry rules once per registry path."""
    return tuple((re.compile(rule.pattern), rule) for rule in registry_rules(path))


BANNED: tuple[tuple[str, str, str], ...] = tuple(
    (rule.pattern, rule.rule, rule.fix) for rule in registry_rules()
)


def iter_sources(root: Path) -> list[Path]:
    """Every .tex, .qmd, and .md file under the configured search roots."""
    found: list[Path] = []
    for name in SEARCH_ROOTS:
        directory = root / name
        if directory.is_dir():
            found.extend(p for p in sorted(directory.rglob("*")) if p.suffix in SUFFIXES)
    for name in ROOT_FILES:
        path = root / name
        if path.is_file() and path.suffix in SUFFIXES:
            found.append(path)
    return sorted(set(found))


def scan(root: Path, registry: Path = SYMBOL_REGISTRY_PATH) -> list[dict[str, object]]:
    """Return one finding per registry-rule occurrence under ``root``."""
    findings: list[dict[str, object]] = []
    for path in iter_sources(root):
        relative = path.relative_to(root).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            text = path.read_text(encoding="utf-8-sig")
        rules = [
            (pattern, rule) for pattern, rule in _compiled(registry) if rule.applies_to(relative)
        ]
        for number, line in enumerate(text.splitlines(), start=1):
            for pattern, rule in rules:
                if pattern.search(line):
                    findings.append(
                        {
                            "file": relative,
                            "line": number,
                            "rule": rule.rule,
                            "term": pattern.pattern,
                            "fix": rule.fix,
                        }
                    )
    return findings


def key(finding: dict[str, object]) -> str:
    """Baseline identity. Deliberately excludes the line number.

    Pinning the line would make every unrelated edit above a permitted mention
    look like a new violation.
    """
    return f"{finding['file']}::{finding['term']}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=REPO_ROOT, help="repository root to scan")
    parser.add_argument(
        "--baseline",
        type=Path,
        help="JSON file of permitted occurrences (a distinct g(x) meaning, or a quoted source)",
    )
    parser.add_argument(
        "--registry",
        type=Path,
        default=SYMBOL_REGISTRY_PATH,
        help="symbol registry JSON declaring forbidden_patterns (default data/agent/"
        "symbol_registry.json)",
    )
    parser.add_argument(
        "--write-baseline", action="store_true", help="rewrite the baseline from the scan"
    )
    args = parser.parse_args()

    try:
        _compiled(args.registry)
    except ValueError as exc:
        print(f"notation gate misconfigured: {exc}", file=sys.stderr)
        return 2

    findings = scan(args.root, registry=args.registry)

    if args.write_baseline:
        if not args.baseline:
            print("--write-baseline requires --baseline", file=sys.stderr)
            return 2
        args.baseline.parent.mkdir(parents=True, exist_ok=True)
        args.baseline.write_text(
            json.dumps(sorted({key(f) for f in findings}), indent=2) + "\n", encoding="utf-8"
        )
        print(f"wrote {len(findings)} permitted occurrence(s) to {args.baseline}")
        return 0

    permitted: set[str] = set()
    if args.baseline and args.baseline.exists():
        permitted = set(json.loads(args.baseline.read_text(encoding="utf-8")))

    new = [f for f in findings if key(f) not in permitted]
    if new:
        for finding in new:
            print(
                f"::error file={finding['file']},line={finding['line']}::"
                f"{finding['rule']}. Use: {finding['fix']}"
            )
        print()
        print(f"{len(new)} notation violation(s). NOTATION.md is the source of truth.")
        return 1

    permitted_count = len(findings)
    print(f"Notation consistent. {permitted_count} permitted occurrence(s) from the baseline.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
