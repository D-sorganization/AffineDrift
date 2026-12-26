"""Warning-only documentation-sprawl audit (reversible pilot, issue #6395).

Two report-only rules. Nothing here deletes, moves, renames or hides a document;
an expired review date re-surfaces a note for a human decision.

* ``root-markdown`` -- a root-level ``*.md`` outside the root-hygiene allowlist.
  The allowlist is imported from :mod:`scripts.check_root_hygiene` so that the
  blocking gate remains the single source of truth for what may live at the root.
* ``note-*`` -- a temporary development note under :data:`NOTES_DIR` must declare
  ``Owner:`` and ``Review date:`` (ISO-8601). The date marks when the note is due
  for review, never when it may be removed.

``--strict`` turns the audit into a blocking check; the default mode reports and
exits zero, which is how CI wires it.
"""

from __future__ import annotations

import argparse
import importlib.util
import re
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from types import ModuleType

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.check_root_hygiene import ALLOWED_TRACKED_ROOT_FILES
from scripts.cli_output import write_stderr, write_stdout

REPO_ROOT = Path(__file__).resolve().parents[1]

#: Temporary development notes live here; each needs an owner and a review date.
NOTES_DIR = "docs/development/notes"

_METADATA_RE = re.compile(
    r"^[ \t>*_-]*(?P<key>owner|review[ _]date|review[ _]by)"
    r"[ \t]*[*_]*[ \t]*:[ \t]*[*_]*[ \t]*(?P<value>[^\r\n]*)$",
    re.IGNORECASE | re.MULTILINE,
)


@dataclass(frozen=True, order=True)
class SprawlWarning:
    """One report-only finding: a stable ``rule``, the offending ``path``, a ``detail``."""

    path: str
    rule: str
    detail: str


def root_markdown_warnings(root: Path) -> tuple[SprawlWarning, ...]:
    """Return a warning per root-level Markdown file the root-hygiene allowlist omits."""
    warnings = [
        SprawlWarning(
            path=path.name,
            rule="root-markdown",
            detail="not in ALLOWED_TRACKED_ROOT_FILES; document it elsewhere or allowlist it",
        )
        for path in sorted(root.glob("*.md"))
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


def _note_warnings(path: Path, note_path: str, today: date) -> list[SprawlWarning]:
    """Apply the owner and review-date contract to one note."""
    metadata = _note_metadata(path.read_text(encoding="utf-8", errors="replace"))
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
    notes_root = root / NOTES_DIR
    if not notes_root.is_dir():
        return ()

    due = date.today() if today is None else today
    warnings: list[SprawlWarning] = []
    for path in sorted(notes_root.rglob("*.md")):
        if path.is_file():
            warnings.extend(_note_warnings(path, path.relative_to(root).as_posix(), due))

    return tuple(sorted(warnings))


def run_checks(root: Path = REPO_ROOT, today: date | None = None) -> tuple[SprawlWarning, ...]:
    """Run both rules against ``root`` and return every warning."""
    return tuple(sorted((*root_markdown_warnings(root), *note_metadata_warnings(root, today))))


def _load_policy_checker() -> ModuleType:
    """Load src/tools/doc_sprawl_check.py directly without third-party imports."""
    path = REPO_ROOT / "src" / "tools" / "doc_sprawl_check.py"
    spec = importlib.util.spec_from_file_location("doc_sprawl_check_cli", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"checker module not loadable: {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _added_paths(root: Path, base_ref: str) -> list[str]:
    """Return newly added paths between base_ref and HEAD."""
    cmd = ["git", "diff", "--name-only", "--diff-filter=A", f"{base_ref}...HEAD"]
    res = subprocess.run(cmd, cwd=root, capture_output=True, text=True, check=True)
    return [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]


def _run_policy_mode(root: Path, args: argparse.Namespace) -> int:
    """Run the policy-file checker used by the warning-only workflow."""
    mod = _load_policy_checker()
    policy_path = args.policy or REPO_ROOT / "config" / "doc_sprawl_policy.json"
    try:
        policy = mod.load_policy(policy_path)
        targets = (
            args.paths
            if args.paths is not None
            else (_added_paths(root, args.base_ref) if args.base_ref else [])
        )
        findings = mod.evaluate_paths(root, targets, policy, today=date.today())
    except (mod.DocSprawlContractError, subprocess.CalledProcessError, RuntimeError) as exc:
        write_stderr(f"DOC-SPRAWL CONTRACT ERROR: {exc}")
        return 2
    for item in findings:
        write_stdout(f"::warning file={item.path}::[{item.rule}] {item.message}")
    if not findings:
        write_stdout("Doc-sprawl check: no warnings.")
    return 1 if (findings and args.strict) else 0


def main(argv: Sequence[str] | None = None) -> int:
    """Report documentation-sprawl warnings; exit non-zero only under ``--strict``."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=None,
        help="Repository root to audit (defaults to this checkout)",
    )
    parser.add_argument("--repo-root", type=Path, default=None, help="Alias for --root")
    parser.add_argument("--policy", type=Path, default=None, help="Doc-sprawl policy JSON path")
    parser.add_argument("--base-ref", type=str, default=None, help="Base ref for added paths")
    parser.add_argument("--paths", nargs="*", default=None, help="Paths to check explicitly")
    parser.add_argument("--warn-only", action="store_true", help="Report warnings without failing")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero when any warning is reported instead of reporting only",
    )
    args = parser.parse_args(argv)
    root = args.root or args.repo_root or REPO_ROOT

    if args.paths is not None or args.base_ref or args.policy is not None or args.warn_only:
        return _run_policy_mode(root, args)

    warnings = run_checks(root)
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
