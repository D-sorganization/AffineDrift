"""Governed UpstreamDrift permalinks in AffineDrift articles (#5601)."""

from __future__ import annotations

import json
import re
import urllib.error
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any

from scripts.pinned_https import GITHUB_RAW_HOST, read_pinned_https, require_commit_sha

SCHEMA = "affinedrift/upstream-article-link-pins/v2"
LINK_PATTERN = re.compile(
    r"github\.com/D-sorganization/(?:UpstreamDrift|Tools)/(?:tree|blob|commit|raw)/"
    r"([^/\s\)\]\}\"'<>`]+)",
    re.IGNORECASE,
)
RAW_LINK_PATTERN = re.compile(
    r"raw\.githubusercontent\.com/D-sorganization/(?:UpstreamDrift|Tools)/"
    r"([^/\s\)\]\}\"'<>`#?]+)",
    re.IGNORECASE,
)
FULL_SHA = re.compile(r"^[0-9a-f]{40}$")
ABBREVIATED_SHA = re.compile(r"^[0-9a-f]{7,39}$")
SCAN_SUFFIXES = (".qmd", ".md")
DEFAULT_SCAN_ROOTS = ("articles",)
_REF_TERMINATORS = re.compile(r"[#?]")
_TRAILING_PUNCTUATION = ".,;:"


def load_contract(path: Path) -> dict[str, Any]:
    """Load and validate the article link pin contract."""
    document: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    if document.get("schema_version") != SCHEMA:
        raise ValueError(f"unexpected schema_version: {document.get('schema_version')}")
    governed = document.get("governed_sources")
    if not isinstance(governed, list) or not governed:
        raise ValueError("governed_sources must be a non-empty list")
    scan_roots = document.get("unpinned_scan_roots")
    if not isinstance(scan_roots, list) or not scan_roots:
        raise ValueError("unpinned_scan_roots must be a non-empty list")
    return document


def _iter_scan_files(root: Path, scan_roots: Sequence[str]) -> Iterable[Path]:
    """Yield Markdown and Quarto sources under each configured scan root."""
    for rel in scan_roots:
        base = root / rel
        if not base.is_dir():
            continue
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
    """HEAD each ``remote_paths`` entry via raw.githubusercontent.com."""
    findings: list[str] = []
    fetcher = fetch_path or _default_fetch

    for entry in document["governed_sources"]:
        source_id = str(entry.get("id", entry.get("path", "?")))
        for item in entry.get("remote_paths") or []:
            commit = str(item["commit"])
            repo_path = str(item["path"]).lstrip("/")
            try:
                require_commit_sha(commit)
            except ValueError as error:
                findings.append(f"{source_id}: {error}")
                continue
            try:
                fetcher(commit, repo_path)
            except FileNotFoundError:
                findings.append(f"{source_id}: missing remote path {repo_path} at {commit}")
            except urllib.error.HTTPError as error:
                if error.code == 404:
                    findings.append(f"{source_id}: missing remote path {repo_path} at {commit}")
                else:
                    findings.append(f"{source_id}: HTTP {error.code} for {repo_path} at {commit}")
            except OSError as error:
                findings.append(f"{source_id}: failed to fetch {repo_path}: {error}")
    return findings


def _default_fetch(commit: str, repo_path: str) -> None:
    """Fetch one pinned UpstreamDrift object; raise when the path is missing."""
    url = _raw_url(commit, repo_path)
    read_pinned_https(url, host=GITHUB_RAW_HOST, timeout=60.0)
