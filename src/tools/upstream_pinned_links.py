"""Every pinned UpstreamDrift code permalink in AffineDrift prose (#5601).

``data/companion/upstream_pinned_links.json`` names the prose sources to scan.
Structural checks are offline (full commit SHAs, non-empty blob paths); remote
checks fetch each unique blob target from raw.githubusercontent.com.
"""

from __future__ import annotations

import json
import re
import urllib.error
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from scripts.pinned_https import GITHUB_RAW_HOST, read_pinned_https, require_commit_sha

SCHEMA = "affinedrift/upstream-pinned-links/v1"
PINNED_LINK = re.compile(
    r"https?://github\.com/D-sorganization/UpstreamDrift/(?P<ref>blob|tree)/"
    r"(?P<commit>[0-9a-fA-F]{7,40})(?P<path>/[^\s)\"'<>\]]*)?"
)
RAW_LINK = re.compile(
    r"https?://raw\.githubusercontent\.com/D-sorganization/UpstreamDrift/"
    r"(?P<commit>[0-9a-fA-F]{7,40})(?P<path>/[^\s)\"'<>\]]+)"
)
SCAN_SUFFIXES = (".qmd", ".md")
_TRAILING_PUNCTUATION = ".,;:!?"


@dataclass(frozen=True)
class PinnedLink:
    """One pinned UpstreamDrift permalink found in a prose source."""

    source: str
    line: int
    ref: str
    commit: str
    path: str


def load_contract(path: Path) -> dict[str, Any]:
    """Load and validate the pinned-link scan contract."""
    document: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    if document.get("schema_version") != SCHEMA:
        raise ValueError(f"unexpected schema_version: {document.get('schema_version')}")
    roots = document.get("scan_roots")
    if not isinstance(roots, list) or not roots:
        raise ValueError("scan_roots must be a non-empty list")
    return document


def _line_number(text: str, index: int) -> int:
    """Return the 1-based line number for a character offset in ``text``."""
    return text.count("\n", 0, index) + 1


def _clean_path(raw: str | None) -> str:
    """Strip an anchor, surrounding slashes and trailing prose punctuation."""
    path = (raw or "").split("#", 1)[0].strip("/")
    return path.rstrip(_TRAILING_PUNCTUATION)


def extract_links(text: str, source: str = "") -> list[PinnedLink]:
    """Extract pinned UpstreamDrift blob, tree and raw links from ``text``."""
    found: list[tuple[int, PinnedLink]] = []
    for match in PINNED_LINK.finditer(text):
        found.append(
            (
                match.start(),
                PinnedLink(
                    source=source,
                    line=_line_number(text, match.start()),
                    ref=match.group("ref"),
                    commit=match.group("commit"),
                    path=_clean_path(match.group("path")),
                ),
            )
        )
    for match in RAW_LINK.finditer(text):
        found.append(
            (
                match.start(),
                PinnedLink(
                    source=source,
                    line=_line_number(text, match.start()),
                    ref="raw",
                    commit=match.group("commit"),
                    path=_clean_path(match.group("path")),
                ),
            )
        )
    return [link for _, link in sorted(found, key=lambda item: item[0])]


def iter_sources(document: dict[str, Any], root: Path) -> Iterable[tuple[str, str]]:
    """Yield ``(relative path, text)`` for every configured prose source."""
    exclusions = tuple(
        str(item).replace("\\", "/").strip("/") for item in document.get("exclude_paths") or []
    )
    seen: set[str] = set()
    for entry in document["scan_roots"]:
        base = root / str(entry)
        candidates = [base] if base.is_file() else sorted(base.rglob("*")) if base.is_dir() else []
        for path in candidates:
            if not path.is_file() or path.suffix not in SCAN_SUFFIXES:
                continue
            rel = path.relative_to(root).as_posix()
            excluded = any(rel == item or rel.startswith(f"{item}/") for item in exclusions)
            if rel in seen or excluded:
                continue
            seen.add(rel)
            yield rel, path.read_text(encoding="utf-8")


def scan_links(document: dict[str, Any], root: Path) -> list[PinnedLink]:
    """Return every pinned UpstreamDrift link in the configured sources."""
    links: list[PinnedLink] = []
    for rel, text in iter_sources(document, root):
        links.extend(extract_links(text, rel))
    return links


def verify_links(document: dict[str, Any], root: Path) -> list[str]:
    """Return structural findings: abbreviated pins and pathless blob links."""
    findings: list[str] = []
    for rel, text in iter_sources(document, root):
        for link in extract_links(text, rel):
            if len(link.commit) != 40:
                findings.append(f"{rel}:{link.line}: abbreviated UpstreamDrift pin {link.commit}")
            elif link.ref != "tree" and not link.path:
                findings.append(f"{rel}:{link.line}: {link.ref} link has no path")
    return findings


FetchPath = Callable[[str, str], None]


def _raw_url(commit: str, path: str) -> str:
    """Build a pinned raw.githubusercontent.com URL for an UpstreamDrift path."""
    commit = require_commit_sha(commit)
    return f"https://{GITHUB_RAW_HOST}/D-sorganization/UpstreamDrift/{commit}/{path.lstrip('/')}"


def _default_fetch(commit: str, path: str) -> None:
    """Fetch one pinned UpstreamDrift object; raise when the path is missing."""
    read_pinned_https(_raw_url(commit, path), host=GITHUB_RAW_HOST)


def _remote_targets(document: dict[str, Any], root: Path) -> list[PinnedLink]:
    """Return the first link for each unique blob/raw target, in source order."""
    targets: dict[tuple[str, str], PinnedLink] = {}
    for link in scan_links(document, root):
        if link.ref == "tree" or len(link.commit) != 40 or not link.path:
            continue
        targets.setdefault((link.commit.lower(), link.path), link)
    return list(targets.values())


def _check_target(link: PinnedLink, fetch: FetchPath) -> str | None:
    """Fetch one target and return a finding when it is missing or unreachable."""
    try:
        fetch(link.commit.lower(), link.path)
    except FileNotFoundError:
        return f"{link.source}:{link.line}: missing remote path {link.path} at {link.commit}"
    except urllib.error.HTTPError as error:
        return f"{link.source}:{link.line}: HTTP {error.code} for {link.path} at {link.commit}"
    except OSError as error:
        return f"{link.source}:{link.line}: failed to fetch {link.path}: {error}"
    return None


def verify_remote_links(
    document: dict[str, Any],
    root: Path,
    fetch_path: FetchPath | None = None,
    max_workers: int = 1,
) -> list[str]:
    """Fetch each unique pinned blob/raw target and report missing paths."""
    if max_workers < 1:
        raise ValueError("max_workers must be at least 1")
    fetch = fetch_path or _default_fetch
    targets = _remote_targets(document, root)
    if max_workers == 1:
        results = [_check_target(link, fetch) for link in targets]
    else:
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            results = list(pool.map(lambda link: _check_target(link, fetch), targets))
    return [finding for finding in results if finding]
