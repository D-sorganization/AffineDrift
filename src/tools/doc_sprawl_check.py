"""Warning-only documentation sprawl and temporary-note hygiene checks (#6395)."""

from __future__ import annotations

import fnmatch
import json
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path, PurePosixPath

MAX_POLICY_BYTES = 131_072
HEADER_SCAN_LINES = 25
METADATA_FIELD_SEP = "·"
GLOB_CHARS = "*?["
IGNORE_FILE_NAMES = (".ignore", ".cursorignore", ".agyignore")
_METADATA_NOISE_RE = re.compile(r"[*`]")
# The superseded banners this pilot introduces carry Owner and Review Date after a
# middot separator on one line, so metadata is read from anywhere in the line.
_ISO_RE = re.compile(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)")
_OWNER_RE = re.compile(r"(?<![\w-])owner\s*:\s*(.+)", re.I)
_REVIEW_RE = re.compile(r"(?<![\w-])review[\s_-]*date\b\s*:\s*(.+)", re.I)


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


def _metadata_value(pattern: re.Pattern[str], line: str) -> str | None:
    """Return the separator-bounded value of a metadata key, or None when absent or empty."""
    match = pattern.search(_METADATA_NOISE_RE.sub("", line).strip())
    if match is None:
        return None
    value = match.group(1).split(METADATA_FIELD_SEP)[0]
    return value.strip().strip("'\"") or None


def _extract_metadata(content: str) -> tuple[str | None, date | None]:
    """Extract owner and ISO review_date from top metadata lines."""
    owner, rdate = None, None
    for line in content.splitlines()[:HEADER_SCAN_LINES]:
        if owner is None:
            owner = _metadata_value(_OWNER_RE, line)
        if rdate is None and (stamp := _metadata_value(_REVIEW_RE, line)):
            token = _ISO_RE.search(stamp)
            if token is not None:
                try:
                    rdate = date.fromisoformat(token.group(0))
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


def _rule_hides_path(norm: str, rel: str) -> bool:
    """Return True when a normalized gitignore rule can hide the protected path."""
    if not norm:
        return False
    if any(char in norm for char in GLOB_CHARS):
        if fnmatch.fnmatch(rel, norm) or fnmatch.fnmatch(rel, f"{norm}/**"):
            return True
        dir_part, _, tail = norm.rpartition("/")
        if dir_part.strip("*/") or not tail or "**" in tail:
            return False
        return fnmatch.fnmatch(PurePosixPath(rel).name, tail)
    if "/" in norm:
        return rel == norm or rel.startswith(f"{norm}/")
    return norm in PurePosixPath(rel).parts


def _protected_paths(policy: DocSprawlPolicy, repo_root: Path | None) -> list[tuple[str, str]]:
    """Return (declared entry, concrete path) pairs that no exclusion rule may hide.

    A directory entry also protects every file currently inside it, so a rule naming
    one of those files is reported and not only a rule naming the directory itself.
    """
    pairs = [(prot, normalize_repo_path(prot)) for prot in policy.protected_never_exclude]
    if repo_root is None or not repo_root.is_dir():
        return pairs
    for entry in policy.protected_never_exclude:
        rel = normalize_repo_path(entry)
        if not entry.endswith("/") or not (repo_root / rel).is_dir():
            continue
        for child in sorted((repo_root / rel).rglob("*")):
            if child.is_file():
                pairs.append((entry, child.relative_to(repo_root).as_posix()))
    return pairs


def check_ignore_safety(
    ignore_lines: Sequence[str], policy: DocSprawlPolicy, *, repo_root: Path | None = None
) -> list[SprawlFinding]:
    """Ensure ignore patterns, including globs, cannot hide protected active documentation."""
    if not isinstance(policy, DocSprawlPolicy):
        raise DocSprawlContractError("policy must be a DocSprawlPolicy")
    if repo_root is not None and not isinstance(repo_root, Path):
        raise DocSprawlContractError("repo_root must be a Path or None")
    out: list[SprawlFinding] = []
    targets = _protected_paths(policy, repo_root)
    for raw in _req_seq("ignore_lines", [ln for ln in ignore_lines if ln.strip()]):
        rule = raw.strip()
        if rule.startswith(("#", "!")):
            continue
        norm = rule.rstrip("/").lstrip("/")
        for entry, concrete in targets:
            if _rule_hides_path(norm, concrete):
                out.append(
                    SprawlFinding("ignore_hides_protected_doc", entry, f"'{rule}' hides {concrete}")
                )
    return out


def check_repo_ignore_files(repo_root: Path, policy: DocSprawlPolicy) -> list[SprawlFinding]:
    """Warn when a committed agent-exclusion file can hide a protected documentation path."""
    if not isinstance(repo_root, Path) or not repo_root.is_dir():
        raise DocSprawlContractError(f"repo_root must be a directory: {repo_root}")
    out: list[SprawlFinding] = []
    for name in IGNORE_FILE_NAMES:
        ignore_file = repo_root / name
        if not ignore_file.is_file():
            continue
        lines = ignore_file.read_text(encoding="utf-8", errors="replace").splitlines()
        out.extend(
            SprawlFinding(finding.rule, name, finding.message)
            for finding in check_ignore_safety(lines, policy, repo_root=repo_root)
        )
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
    out.extend(check_repo_ignore_files(repo_root, policy))
    for raw in paths:
        rel = normalize_repo_path(raw)
        if (target := repo_root / rel).is_file():
            out.extend(
                check_temp_note_metadata(
                    rel, target.read_text(encoding="utf-8", errors="replace"), policy, today=cur
                )
            )
    return out
