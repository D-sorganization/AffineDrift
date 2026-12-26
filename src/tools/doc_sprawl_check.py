"""Warning-only documentation sprawl and temporary-note hygiene checks (#6395)."""

from __future__ import annotations

import json
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path, PurePosixPath

MAX_POLICY_BYTES = 131_072
HEADER_SCAN_LINES = 25
_ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_OWNER_RE = re.compile(r"^(?:>\s*)?(?:\*\*)?owner(?:\*\*)?\s*:\s*(.+?)\s*$", re.I)
_REVIEW_RE = re.compile(r"^(?:>\s*)?(?:\*\*)?review[ _-]?date(?:\*\*)?\s*:\s*(.+?)\s*$", re.I)


class DocSprawlContractError(ValueError):
    """Fail-closed Design by Contract violation for doc-sprawl validation."""


@dataclass(frozen=True)
class DocSprawlPolicy:
    """Repo-specific documentation sprawl policy loaded from JSON."""

    allowed_root_markdown: frozenset[str]
    temporary_note_prefixes: tuple[str, ...]
    temporary_note_exempt_paths: frozenset[str]
    protected_never_exclude: tuple[str, ...]


@dataclass(frozen=True)
class SprawlFinding:
    """Single advisory documentation hygiene finding."""

    rule: str
    path: str
    message: str
    severity: str = "warning"


def _req_str(name: str, value: object, *, allow_empty: bool = False) -> str:
    """Validate a NUL-free string, rejecting NaN/inf and wrong types."""
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        raise DocSprawlContractError(f"{name} must not be NaN/inf")
    if not isinstance(value, str) or "\x00" in value:
        raise DocSprawlContractError(f"{name} must be a NUL-free str")
    if not allow_empty and not value.strip():
        raise DocSprawlContractError(f"{name} must be non-empty")
    return value


def _req_seq(name: str, value: object) -> tuple[str, ...]:
    """Validate a non-string sequence of strings."""
    if isinstance(value, (str, bytes, bool)) or not isinstance(value, Sequence):
        raise DocSprawlContractError(f"{name} must be a sequence of strings")
    return tuple(_req_str(f"{name}[{i}]", item) for i, item in enumerate(value))


def _req_date(value: object) -> date | None:
    """Validate an optional datetime.date (rejecting bools)."""
    if value is not None and (isinstance(value, bool) or type(value) is not date):
        raise DocSprawlContractError("today must be datetime.date or None")
    return value


def normalize_repo_path(path: str) -> str:
    """Return canonical POSIX-style repo-relative path."""
    clean = _req_str("path", path).strip().replace("\\", "/")
    while clean.startswith("./"):
        clean = clean[2:]
    if clean.startswith("/"):
        raise DocSprawlContractError(f"path must be repo-relative: {path!r}")
    return clean


def load_policy(policy_path: Path) -> DocSprawlPolicy:
    """Load and contract-validate ``config/doc_sprawl_policy.json``."""
    if not isinstance(policy_path, Path) or not policy_path.is_file():
        raise DocSprawlContractError(f"Policy file not found: {policy_path}")
    raw = policy_path.read_bytes()
    if len(raw) > MAX_POLICY_BYTES:
        raise DocSprawlContractError("Policy file exceeds size cap")
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise DocSprawlContractError(f"Invalid policy JSON: {exc}") from None
    if not isinstance(data, dict):
        raise DocSprawlContractError("Policy root must be a JSON object")
    exempt = _req_seq("temporary_note_exempt_paths", data.get("temporary_note_exempt_paths", []))
    allowed = frozenset(_req_seq("allowed_root_markdown", data.get("allowed_root_markdown")))
    prefixes = _req_seq("temporary_note_prefixes", data.get("temporary_note_prefixes"))
    protected = _req_seq("protected_never_exclude", data.get("protected_never_exclude", []))
    return DocSprawlPolicy(allowed, prefixes, frozenset(exempt), protected)


def check_root_markdown(
    changed_paths: Sequence[str], policy: DocSprawlPolicy
) -> list[SprawlFinding]:
    """Warn on root-level Markdown files outside the repo allowlist."""
    if not isinstance(policy, DocSprawlPolicy):
        raise DocSprawlContractError("policy must be a DocSprawlPolicy")
    out: list[SprawlFinding] = []
    for raw in _req_seq("changed_paths", changed_paths):
        rel = normalize_repo_path(raw)
        p = PurePosixPath(rel)
        if (
            len(p.parts) == 1
            and p.suffix.lower() == ".md"
            and rel not in policy.allowed_root_markdown
        ):
            out.append(SprawlFinding("root_markdown_sprawl", rel, f"Unallowlisted root: {rel}"))
    return out


def _extract_metadata(content: str) -> tuple[str | None, date | None]:
    """Extract owner and ISO review_date from top metadata lines."""
    owner, rdate = None, None
    for line in content.splitlines()[:HEADER_SCAN_LINES]:
        s = line.strip()
        if owner is None and (m := _OWNER_RE.match(s)):
            owner = m.group(1).strip().strip("'\"") or None
        if rdate is None and (m := _REVIEW_RE.match(s)):
            tok = m.group(1).strip().strip("'\"").split()[0].strip("`")
            if _ISO_RE.match(tok):
                try:
                    rdate = date.fromisoformat(tok)
                except ValueError:
                    rdate = None
    return owner, rdate


def check_temp_note_metadata(
    path: str, content: str, policy: DocSprawlPolicy, *, today: date | None = None
) -> list[SprawlFinding]:
    """Warn when a new temporary dev note lacks owner/review_date or is review-due."""
    if not isinstance(policy, DocSprawlPolicy):
        raise DocSprawlContractError("policy must be a DocSprawlPolicy")
    rel, cur = normalize_repo_path(path), _req_date(today)
    text = _req_str("content", content, allow_empty=True)
    in_scope = any(rel.startswith(p) for p in policy.temporary_note_prefixes)
    if not rel.lower().endswith(".md") or rel in policy.temporary_note_exempt_paths or not in_scope:
        return []
    owner, rdate = _extract_metadata(text)
    out: list[SprawlFinding] = []
    if not owner:
        out.append(SprawlFinding("temp_note_missing_owner", rel, "Missing 'owner' metadata."))
    if rdate is None:
        out.append(SprawlFinding("temp_note_missing_review_date", rel, "Missing 'review_date'."))
    elif cur is not None and rdate < cur:
        msg = f"Review date {rdate.isoformat()} passed; review due (never auto-delete)."
        out.append(SprawlFinding("temp_note_review_due", rel, msg))
    return out


def check_ignore_safety(
    ignore_lines: Sequence[str], policy: DocSprawlPolicy
) -> list[SprawlFinding]:
    """Ensure ignore patterns do not hide protected active documentation paths."""
    if not isinstance(policy, DocSprawlPolicy):
        raise DocSprawlContractError("policy must be a DocSprawlPolicy")
    out: list[SprawlFinding] = []
    for raw in _req_seq("ignore_lines", [ln for ln in ignore_lines if ln.strip()]):
        rule = raw.strip()
        if rule.startswith(("#", "!")):
            continue
        norm = rule.lstrip("/")
        for prot in policy.protected_never_exclude:
            if prot == norm or prot.startswith(norm):
                out.append(SprawlFinding("ignore_hides_protected_doc", prot, f"Hides {prot}"))
    return out


def evaluate_paths(
    repo_root: Path,
    changed_paths: Sequence[str],
    policy: DocSprawlPolicy,
    *,
    today: date | None = None,
) -> list[SprawlFinding]:
    """Run all warning-only doc-sprawl checks over repo-relative paths."""
    if not isinstance(repo_root, Path) or not repo_root.is_dir():
        raise DocSprawlContractError(f"repo_root must be a directory: {repo_root}")
    paths, cur = _req_seq("changed_paths", changed_paths), _req_date(today)
    out = check_root_markdown(paths, policy)
    for raw in paths:
        rel = normalize_repo_path(raw)
        if (target := repo_root / rel).is_file():
            out.extend(
                check_temp_note_metadata(
                    rel, target.read_text(encoding="utf-8", errors="replace"), policy, today=cur
                )
            )
    return out
