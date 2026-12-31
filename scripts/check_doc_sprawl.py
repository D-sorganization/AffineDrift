"""Warning-only documentation-sprawl audit (reversible pilot, issue #6395).

Three report-only rules. Nothing here deletes, moves, renames or hides a document;
an expired review date re-surfaces a note for a human decision.

* ``root-markdown`` -- a root-level ``*.md`` outside the root-hygiene allowlist.
  The allowlist is imported from :mod:`scripts.check_root_hygiene` so that the
  blocking gate remains the single source of truth for what may live at the root.
* ``note-*`` -- a temporary development note under :data:`NOTES_DIR` must declare
  ``Owner:`` and ``Review date:`` (ISO-8601). The date marks when the note is due
  for review, never when it may be removed.
* ``ignore-hides-protected-doc`` -- any agent exclusion file under
  :data:`IGNORE_FILE_NAMES` is evaluated live against :data:`PROTECTED_NEVER_EXCLUDE`
  (and files inside protected directories on disk) so glob or basename rules cannot
  hide active ADRs, specs, policies or citation records.

``--strict`` turns the audit into a blocking check; the default mode reports and
exits zero, which is how CI wires it.
"""

from __future__ import annotations

import argparse
import fnmatch
import math
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path, PurePosixPath

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.check_root_hygiene import ALLOWED_TRACKED_ROOT_FILES
from scripts.cli_output import write_stderr, write_stdout

REPO_ROOT = Path(__file__).resolve().parents[1]

#: Temporary development notes live here; each needs an owner and a review date.
NOTES_DIR = "docs/development/notes"

#: Agent exclusion files scanned by the ignore-safety guard when present.
IGNORE_FILE_NAMES: tuple[str, ...] = (".cursorignore", ".agyignore", ".ignore")

#: Active documentation paths that no exclusion rule may hide.
PROTECTED_NEVER_EXCLUDE: tuple[str, ...] = (
    "docs/adr/",
    "docs/development/doc-sprawl-policy.md",
    "docs/development/motion-measurement/REFERENCES.md",
    "docs/development/technical-scientific-audit/2026-12-22/README.md",
    "NOTATION.md",
    "PARAMETERS.md",
    "SPEC.md",
)

_GLOB_CHARS = "*?["

_METADATA_RE = re.compile(
    r"^[ \t>*_-]*(?P<key>owner|review[ _]date|review[ _]by)"
    r"[ \t]*[*_]*[ \t]*:[ \t]*[*_]*[ \t]*(?P<value>[^\r\n]*)$",
    re.IGNORECASE | re.MULTILINE,
)


class DocSprawlContractError(ValueError):
    """Fail-closed Design by Contract violation for documentation-sprawl inputs."""


@dataclass(frozen=True, order=True)
class SprawlWarning:
    """One report-only finding: a stable ``rule``, the offending ``path``, a ``detail``."""

    path: str
    rule: str
    detail: str


def _req_root(root: object) -> Path:
    """Validate that ``root`` is a :class:`Path` instance (rejecting bool/str/NaN)."""
    if not isinstance(root, Path):
        raise DocSprawlContractError("root must be a pathlib.Path")
    return root


def _req_date(value: object) -> date | None:
    """Validate an optional :class:`datetime.date` (rejecting bool and datetime)."""
    if value is not None and (isinstance(value, bool) or type(value) is not date):
        raise DocSprawlContractError("today must be a datetime.date or None")
    return value


def _req_str(name: str, value: object, *, allow_empty: bool = False) -> str:
    """Validate a NUL-free string, rejecting NaN/inf, bools and wrong types."""
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        raise DocSprawlContractError(f"{name} must not be NaN/inf")
    if not isinstance(value, str) or "\x00" in value:
        raise DocSprawlContractError(f"{name} must be a NUL-free str")
    if not allow_empty and not value.strip():
        raise DocSprawlContractError(f"{name} must be non-empty")
    return value


def _req_str_seq(name: str, value: object, *, allow_empty_items: bool = False) -> tuple[str, ...]:
    """Validate a non-string sequence of NUL-free strings."""
    if isinstance(value, (str, bytes, bool)) or not isinstance(value, Sequence):
        raise DocSprawlContractError(f"{name} must be a sequence of strings")
    return tuple(
        _req_str(f"{name}[{index}]", item, allow_empty=allow_empty_items)
        for index, item in enumerate(value)
    )


def _normalize_rel_path(path: str) -> str:
    """Return a canonical POSIX-style repo-relative path."""
    clean = _req_str("path", path).strip().replace("\\", "/")
    while clean.startswith("./"):
        clean = clean[2:]
    if clean.startswith("/"):
        raise DocSprawlContractError(f"path must be repo-relative: {path!r}")
    return clean.rstrip("/")


def root_markdown_warnings(root: Path) -> tuple[SprawlWarning, ...]:
    """Return a warning per root-level Markdown file the root-hygiene allowlist omits."""
    repo_root = _req_root(root)
    warnings = [
        SprawlWarning(
            path=path.name,
            rule="root-markdown",
            detail="not in ALLOWED_TRACKED_ROOT_FILES; document it elsewhere or allowlist it",
        )
        for path in sorted(repo_root.glob("*.md"))
        if path.is_file() and path.name not in ALLOWED_TRACKED_ROOT_FILES
    ]
    return tuple(warnings)


def _note_metadata(text: str) -> dict[str, str]:
    """Extract the declared note metadata without trusting field order or markup."""
    metadata: dict[str, str] = {}
    for match in _METADATA_RE.finditer(text):
        value = match.group("value").strip(" \t*_")
        if not value:
            continue
        key = match.group("key").lower()
        canonical = "owner" if key == "owner" else "review date"
        metadata.setdefault(canonical, value)
    return metadata


#: Banner marking a verified-superseded snapshot; snapshots are exempt from the
#: temporary-note owner/review-date contract (#6399).
SUPERSEDED_BANNER_PREFIX = "> **Superseded ("


def _note_warnings(path: Path, note_path: str, today: date) -> list[SprawlWarning]:
    """Apply the owner and review-date contract to one note."""
    text = path.read_text(encoding="utf-8", errors="replace")
    if text.lstrip().startswith(SUPERSEDED_BANNER_PREFIX):
        return []
    metadata = _note_metadata(text)
    warnings: list[SprawlWarning] = []

    if "owner" not in metadata:
        warnings.append(
            SprawlWarning(
                path=note_path,
                rule="note-owner",
                detail="no Owner: field; name the person or lane that owns this note",
            )
        )

    raw_review_date = metadata.get("review date")
    if raw_review_date is None:
        warnings.append(
            SprawlWarning(
                path=note_path,
                rule="note-review-date",
                detail="no Review date: field; add the ISO-8601 date the note is due for review",
            )
        )
        return warnings

    try:
        review_date = date.fromisoformat(raw_review_date)
    except ValueError:
        warnings.append(
            SprawlWarning(
                path=note_path,
                rule="note-review-date-invalid",
                detail=f"Review date: {raw_review_date!r} is not an ISO-8601 date (YYYY-MM-DD)",
            )
        )
        return warnings

    if review_date < today:
        warnings.append(
            SprawlWarning(
                path=note_path,
                rule="note-review-expired",
                detail=f"review was due {review_date.isoformat()}; re-review it, then extend the date",
            )
        )

    return warnings


def note_metadata_warnings(root: Path, today: date | None = None) -> tuple[SprawlWarning, ...]:
    """Return a warning per note under :data:`NOTES_DIR` that breaks the metadata contract."""
    repo_root = _req_root(root)
    validated_today = _req_date(today)
    notes_root = repo_root / NOTES_DIR
    if not notes_root.is_dir():
        return ()

    due = date.today() if validated_today is None else validated_today
    warnings: list[SprawlWarning] = []
    for path in sorted(notes_root.rglob("*.md")):
        if path.is_file():
            warnings.extend(_note_warnings(path, path.relative_to(repo_root).as_posix(), due))

    return tuple(sorted(warnings))


def _rule_hides_path(norm: str, rel: str) -> bool:
    """Return True when a normalized gitignore rule can hide the protected path."""
    if not norm:
        return False
    if any(char in norm for char in _GLOB_CHARS):
        if fnmatch.fnmatch(rel, norm) or fnmatch.fnmatch(rel, f"{norm}/**"):
            return True
        dir_part, _, tail = norm.rpartition("/")
        if dir_part.strip("*/") or not tail or "**" in tail:
            return False
        return fnmatch.fnmatch(PurePosixPath(rel).name, tail)
    if "/" in norm:
        return rel == norm or rel.startswith(f"{norm}/")
    return norm in PurePosixPath(rel).parts


def _protected_targets(protected: Sequence[str], root: Path | None) -> tuple[str, ...]:
    """Expand protected paths with concrete files inside protected directories on disk."""
    targets: list[str] = []
    for entry in protected:
        rel = _normalize_rel_path(entry)
        targets.append(rel)
        if root is None or not entry.endswith("/") or not (root / rel).is_dir():
            continue
        for child in sorted((root / rel).rglob("*")):
            if child.is_file():
                targets.append(child.relative_to(root).as_posix())
    return tuple(targets)


def check_ignore_lines(
    ignore_lines: Sequence[str],
    protected: Sequence[str] = PROTECTED_NEVER_EXCLUDE,
    *,
    root: Path | None = None,
    ignore_file: str = ".cursorignore",
) -> tuple[SprawlWarning, ...]:
    """Warn when any ignore rule (exact, basename or glob) can hide a protected doc."""
    lines = _req_str_seq("ignore_lines", ignore_lines, allow_empty_items=True)
    protected_paths = _req_str_seq("protected", protected)
    validated_root = None if root is None else _req_root(root)
    label = _req_str("ignore_file", ignore_file)
    targets = _protected_targets(protected_paths, validated_root)

    warnings: set[SprawlWarning] = set()
    for raw in lines:
        rule = raw.strip()
        if not rule or rule.startswith(("#", "!")):
            continue
        norm = rule.rstrip("/").lstrip("/")
        for concrete in targets:
            if _rule_hides_path(norm, concrete):
                warnings.add(
                    SprawlWarning(
                        path=label,
                        rule="ignore-hides-protected-doc",
                        detail=f"rule {rule!r} hides protected path {concrete}",
                    )
                )
    return tuple(sorted(warnings))


def ignore_safety_warnings(
    root: Path,
    protected: Sequence[str] = PROTECTED_NEVER_EXCLUDE,
) -> tuple[SprawlWarning, ...]:
    """Recompute ignore-safety warnings live from exclusion files present in ``root``."""
    repo_root = _req_root(root)
    protected_paths = _req_str_seq("protected", protected)
    warnings: list[SprawlWarning] = []
    for name in IGNORE_FILE_NAMES:
        ignore_file = repo_root / name
        if not ignore_file.is_file():
            continue
        lines = ignore_file.read_text(encoding="utf-8", errors="replace").splitlines()
        warnings.extend(
            check_ignore_lines(lines, protected_paths, root=repo_root, ignore_file=name)
        )
    return tuple(sorted(warnings))


def run_checks(root: Path = REPO_ROOT, today: date | None = None) -> tuple[SprawlWarning, ...]:
    """Run all three rules against ``root`` and return every warning."""
    repo_root = _req_root(root)
    validated_today = _req_date(today)
    return tuple(
        sorted(
            (
                *root_markdown_warnings(repo_root),
                *note_metadata_warnings(repo_root, validated_today),
                *ignore_safety_warnings(repo_root),
            )
        )
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Report documentation-sprawl warnings; exit non-zero only under ``--strict``."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=REPO_ROOT,
        help="Repository root to audit (defaults to this checkout)",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--warn-only",
        action="store_true",
        help="Report warnings and exit zero (the default)",
    )
    mode.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero when any warning is reported instead of reporting only",
    )
    args = parser.parse_args(argv)

    warnings = run_checks(args.root)
    for warning in warnings:
        write_stdout(f"warning [{warning.rule}] {warning.path}: {warning.detail}")

    if not warnings:
        write_stdout("Documentation sprawl audit: no warnings.")
        return 0

    write_stdout(f"Documentation sprawl audit: {len(warnings)} warning(s), nothing deleted.")
    if args.strict:
        write_stderr("--strict: warnings are treated as failures.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
