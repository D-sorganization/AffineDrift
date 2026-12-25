"""Governed UpstreamDrift permalinks in AffineDrift articles (#5601)."""

from __future__ import annotations

import json
import re
import urllib.error
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any

from scripts.pinned_https import (
    GITHUB_RAW_HOST,
    PROBE_TIMEOUT_S,
    RETRYABLE_STATUS,
    read_pinned_https,
    require_commit_sha,
)
from src.tools.dbc_contracts import require

SCHEMA = "affinedrift/upstream-article-link-pins/v2"
EXPECTED_PROVIDER = "https://github.com/D-sorganization/UpstreamDrift"
# Case-insensitivity is scoped to the host/org/repo prefix; refs stay exact.
LINK_PATTERN = re.compile(
    r"(?i:github\.com/d-sorganization/(?:upstreamdrift|tools)/(?:tree|blob|commit|raw))/"
    r"([^/\s\)\]\}\"'<>`]+)"
)
RAW_LINK_PATTERN = re.compile(
    r"(?i:raw\.githubusercontent\.com/d-sorganization/(?:upstreamdrift|tools))/"
    r"([^/\s\)\]\}\"'<>`#?]+)"
)
BARE_ISSUE_PATTERN = re.compile(r"(?<![/\w])(?:UpstreamDrift|Tools|AffineDrift)\s*#\d+\b")
FULL_SHA = re.compile(r"^[0-9a-f]{40}$")
ABBREVIATED_SHA = re.compile(r"^[0-9a-f]{7,39}$")
SCAN_SUFFIXES = (".qmd", ".md")
DEFAULT_SCAN_ROOTS = ("articles", "books", "models", "pages", "repositories", "resources")
REMOTE_TRANSIENT_LIMIT = 5
_REF_TERMINATORS = re.compile(r"[#?]")
_TRAILING_PUNCTUATION = ".,;:"


def load_contract(path: Path) -> dict[str, Any]:
    """Load and validate the article link pin contract."""
    document: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    if document.get("schema_version") != SCHEMA:
        raise ValueError(f"unexpected schema_version: {document.get('schema_version')}")
    if document.get("provider") != EXPECTED_PROVIDER:
        raise ValueError(f"unexpected provider: {document.get('provider')}")
    governed = document.get("governed_sources")
    if not isinstance(governed, list) or not governed:
        raise ValueError("governed_sources must be a non-empty list")
    scan_roots = document.get("unpinned_scan_roots")
    roots: list[Any] = scan_roots if isinstance(scan_roots, list) else []
    ok = isinstance(scan_roots, list) and bool(roots)
    if not ok or not all(isinstance(root, str) and root.strip() for root in roots):
        raise ValueError("unpinned_scan_roots must be a non-empty list of non-empty strings")
    return document


def _iter_scan_files(root: Path, scan_roots: Sequence[str]) -> Iterable[Path]:
    """Yield Markdown and Quarto sources under each configured scan root."""
    resolved_root = root.resolve()
    for rel in scan_roots:
        require(isinstance(rel, str) and bool(rel.strip()), "scan root must be a non-empty string")
        require(not Path(rel).is_absolute(), f"scan root must be relative: {rel}")
        base = root / rel
        resolved = base.resolve()
        require(
            resolved == resolved_root or resolved_root in resolved.parents,
            f"scan root escapes root: {rel}",
        )
        require(base.is_dir(), f"scan root does not exist: {rel}")
        for path in base.rglob("*"):
            if path.suffix in SCAN_SUFFIXES and path.is_file():
                yield path


def _line_number(text: str, index: int) -> int:
    """Return the 1-based line number for a character offset in ``text``."""
    return text.count("\n", 0, index) + 1


def _ref_of(match: re.Match[str]) -> str:
    """Return the commit ref of a matched UpstreamDrift link without fragment or punctuation."""
    ref = _REF_TERMINATORS.split(match.group(1), maxsplit=1)[0]
    return ref.rstrip(_TRAILING_PUNCTUATION)


def _permalink_findings(text: str, label: str) -> list[str]:
    """Flag every UpstreamDrift/Tools tree/blob/commit link that is not a full SHA."""
    findings: list[str] = []
    matches = list(LINK_PATTERN.finditer(text)) + list(RAW_LINK_PATTERN.finditer(text))
    for match in sorted(matches, key=lambda item: item.start()):
        ref = _ref_of(match)
        line = _line_number(text, match.start())
        if FULL_SHA.fullmatch(ref.lower()):
            continue
        if ABBREVIATED_SHA.fullmatch(ref.lower()):
            findings.append(f"{label}:{line}: abbreviated UpstreamDrift pin {ref.lower()}")
        else:
            findings.append(
                f"{label}:{line}: unpinned UpstreamDrift ref {ref!r} (use a full commit SHA)"
            )
    return findings


def find_unpinned_links(root: Path, scan_roots: Sequence[str]) -> list[str]:
    """Return violations for UpstreamDrift permalinks that use a moving ref."""
    findings: list[str] = []
    for path in _iter_scan_files(root, scan_roots):
        findings.extend(
            _permalink_findings(path.read_text(encoding="utf-8"), str(path.relative_to(root)))
        )
    return findings


def find_bare_issue_refs(root: Path, scan_roots: Sequence[str]) -> list[str]:
    """Return findings for bare cross-repo issue tokens such as ``Tools#5072``."""
    findings: list[str] = []
    for path in _iter_scan_files(root, scan_roots):
        text = path.read_text(encoding="utf-8")
        label = path.relative_to(root).as_posix()
        for match in BARE_ISSUE_PATTERN.finditer(text):
            line = _line_number(text, match.start())
            ref = match.group(0)
            findings.append(f"{label}:{line}: bare cross-repo issue ref {ref!r} (use full URL)")
    return findings


def verify_governed_source(root: Path, entry: dict[str, Any]) -> list[str]:
    """Check one governed source for moving refs and abbreviated SHAs."""
    rel = str(entry["path"])
    path = root / rel
    source_id = str(entry.get("id", rel))
    if not path.is_file():
        return [f"{source_id}: missing governed source {rel}"]
    return _permalink_findings(path.read_text(encoding="utf-8"), rel)


def verify_contract(document: dict[str, Any], root: Path) -> list[str]:
    """Verify the unpinned-ref scan and every governed source entry."""
    findings: list[str] = []
    scan_roots = list(document.get("unpinned_scan_roots") or DEFAULT_SCAN_ROOTS)
    findings.extend(find_unpinned_links(root, scan_roots))
    for entry in document["governed_sources"]:
        findings.extend(verify_governed_source(root, entry))
    return findings


def _raw_url(commit: str, repo_path: str) -> str:
    """Build a pinned raw.githubusercontent.com URL for an UpstreamDrift path."""
    commit = require_commit_sha(commit)
    return f"https://{GITHUB_RAW_HOST}/D-sorganization/UpstreamDrift/{commit}/{repo_path}"


def verify_remote_paths(
    document: dict[str, Any],
    fetch_path: Callable[[str, str], None] | None = None,
) -> list[str]:
    """HEAD each ``remote_paths`` entry via raw.githubusercontent.com.

    Duplicate (commit, path) entries are fetched once. After
    ``REMOTE_TRANSIENT_LIMIT`` consecutive transient failures (retryable HTTP
    status or transport error) verification stops issuing requests and reports
    one throttling finding, so a throttled host cannot burn a caller timeout
    path by path (Refs #6355).
    """
    findings: list[str] = []
    fetcher = fetch_path or _default_fetch
    seen: set[tuple[str, str]] = set()
    consecutive_transient = 0

    for entry in document["governed_sources"]:
        source_id = str(entry.get("id", entry.get("path", "?")))
        for item in entry.get("remote_paths") or []:
            commit = str(item["commit"])
            repo_path = str(item["path"]).lstrip("/")
            key = (commit, repo_path)
            if key in seen:
                continue
            seen.add(key)
            finding, transient = _fetch_remote_path(fetcher, source_id, commit, repo_path)
            consecutive_transient = consecutive_transient + 1 if transient else 0
            if finding:
                findings.append(finding)
            if consecutive_transient >= REMOTE_TRANSIENT_LIMIT:
                findings.append(
                    "remote verification stopped after "
                    f"{REMOTE_TRANSIENT_LIMIT} consecutive transient failures "
                    "(host throttled or timing out); remaining paths unchecked"
                )
                return findings
    return findings


def _fetch_remote_path(
    fetcher: Callable[[str, str], None], source_id: str, commit: str, repo_path: str
) -> tuple[str | None, bool]:
    """Fetch one path; return (finding or None, transient?) for breaker accounting."""
    try:
        require_commit_sha(commit)
    except ValueError as error:
        return f"{source_id}: {error}", False
    try:
        fetcher(commit, repo_path)
    except FileNotFoundError:
        return f"{source_id}: missing remote path {repo_path} at {commit}", False
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return f"{source_id}: missing remote path {repo_path} at {commit}", False
        return (
            f"{source_id}: HTTP {error.code} for {repo_path} at {commit}",
            error.code in RETRYABLE_STATUS,
        )
    except OSError as error:
        return f"{source_id}: failed to fetch {repo_path}: {error}", True
    return None, False


def _default_fetch(commit: str, repo_path: str) -> None:
    """Fetch one pinned UpstreamDrift object; raise when the path is missing."""
    url = _raw_url(commit, repo_path)
    read_pinned_https(url, host=GITHUB_RAW_HOST, timeout=PROBE_TIMEOUT_S)
