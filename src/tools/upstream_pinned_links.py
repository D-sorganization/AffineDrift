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
from types import SimpleNamespace
from typing import Any

from scripts.pinned_https import GITHUB_RAW_HOST, read_pinned_https, require_commit_sha
from src.tools.dbc_contracts import require

SCHEMA = "affinedrift/upstream-pinned-links/v1"
EXPECTED_PROVIDER = "https://github.com/D-sorganization/UpstreamDrift"
REPO_NAMES = {"upstreamdrift": "UpstreamDrift", "tools": "Tools"}
PINNED_LINK = re.compile(
    r"(?P<scheme>https?)://(?i:github\.com/d-sorganization/(?P<repo>upstreamdrift|tools)/"
    r"(?P<ref>blob|tree|commit|raw)/)"
    r"(?P<commit>[^/\s)\"'<>`]+)(?P<path>/[^\s)\"'<>\]]*)?"
)
RAW_LINK = re.compile(
    r"(?P<scheme>https?)://(?i:raw\.githubusercontent\.com/d-sorganization/"
    r"(?P<repo>upstreamdrift|tools)/)(?P<commit>[^/\s)\"'<>`]+)"
    r"(?P<path>/[^\s)\"'<>\]]+)"
)
SCAN_SUFFIXES = (".qmd", ".md")
FULL_SHA = re.compile(r"[0-9a-f]{40}")
ABBREVIATED_SHA = re.compile(r"[0-9a-f]{7,39}")
_TRAILING_PUNCTUATION = ".,;:!?"


@dataclass(frozen=True)
class PinnedLink:
    """One pinned UpstreamDrift permalink found in a prose source."""

    source: str
    line: int
    ref: str
    commit: str
    path: str
    repo: str = "UpstreamDrift"
    secure: bool = True


def load_contract(path: Path) -> dict[str, Any]:
    """Load and validate the pinned-link scan contract."""
    document: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    require(isinstance(document, dict), "contract must be a JSON object")
    schema = document.get("schema_version")
    require(schema == SCHEMA, f"unexpected schema_version: {schema}")
    provider = document.get("provider")
    require(provider == EXPECTED_PROVIDER, f"invalid provider: {provider!r}")
    roots = document.get("scan_roots")
    ok_roots = isinstance(roots, list) and all(isinstance(i, str) and i.strip() for i in roots)
    require(ok_roots, "scan_roots must be a non-empty list of non-empty strings")
    excludes = document.get("exclude_paths")
    ok_excludes = isinstance(excludes, list) and all(isinstance(i, str) for i in excludes)
    require(ok_excludes, "exclude_paths must be a list of strings")
    return document


def _validated_scan_roots(document: dict[str, Any], root: Path) -> list[str]:
    """Return the contract's relative scan roots after containment checks."""
    require(root.is_dir(), f"repo root is not a directory: {root}")
    raw_roots = document.get("scan_roots")
    roots: list[Any] = raw_roots if isinstance(raw_roots, list) else []
    require(bool(roots), "scan_roots must be a non-empty list")
    resolved_root = root.resolve()
    validated: list[str] = []
    for entry in roots:
        ok = isinstance(entry, str) and bool(entry.strip())
        require(ok, "scan_roots entries must be non-empty strings")
        require(not Path(entry).is_absolute(), f"scan_root must be relative: {entry}")
        target = (root / entry).resolve()
        inside = target == resolved_root or resolved_root in target.parents
        require(inside and target.exists(), f"scan_root missing or outside root: {entry}")
        validated.append(entry)
    return validated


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
                    repo=REPO_NAMES[match.group("repo").lower()],
                    secure=match.group("scheme").lower() == "https",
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
                    repo=REPO_NAMES[match.group("repo").lower()],
                    secure=match.group("scheme").lower() == "https",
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
    for entry in _validated_scan_roots(document, root):
        base = root / entry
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


def _commit_finding(rel: str, link: PinnedLink) -> str | None:
    """Return a finding when ``link.commit`` is not a lowercase 40-hex SHA."""
    lower = link.commit.lower()
    if FULL_SHA.fullmatch(link.commit):
        return None
    if len(link.commit) == 40 and FULL_SHA.fullmatch(lower):
        return (
            f"{rel}:{link.line}: non-lowercase {link.repo} pin {link.commit}"
            " (use a lowercase 40-hex commit SHA)"
        )
    if ABBREVIATED_SHA.fullmatch(lower):
        return f"{rel}:{link.line}: abbreviated {link.repo} pin {link.commit}"
    return (
        f"{rel}:{link.line}: unpinned {link.repo} ref {link.commit!r}"
        " (use a lowercase 40-hex commit SHA)"
    )


def _document_and_root(
    first: dict[str, Any] | Path, second: dict[str, Any] | Path
) -> tuple[dict[str, Any], Path]:
    """Normalize one contract mapping and one repository root given in either order."""
    if isinstance(first, dict) and not isinstance(second, dict):
        return first, Path(second)
    if isinstance(second, dict) and not isinstance(first, dict):
        return second, Path(first)
    require(False, "expected one contract mapping and one repository root path")
    raise AssertionError("unreachable")


def verify_links(document: dict[str, Any] | Path, root: Path | dict[str, Any]) -> list[str]:
    """Return structural findings on pinned UpstreamDrift/Tools links."""
    doc, repo_root = _document_and_root(document, root)
    findings: list[str] = []
    for rel, text in iter_sources(doc, repo_root):
        for link in extract_links(text, rel):
            if not link.secure:
                findings.append(
                    f"{rel}:{link.line}: insecure http:// link for {link.repo} {link.commit}"
                )
            commit_finding = _commit_finding(rel, link)
            if commit_finding:
                findings.append(commit_finding)
                continue
            if link.ref not in {"tree", "commit"} and not link.path:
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


def _remote_targets(
    document: dict[str, Any], root: Path, *, include_tree: bool = False
) -> list[PinnedLink]:
    """Return the first link per unique pinned target, in source order."""
    targets: dict[tuple[str, str, str, str], PinnedLink] = {}
    for link in scan_links(document, root):
        if not link.secure or not FULL_SHA.fullmatch(link.commit) or not link.path:
            continue
        if not include_tree and (link.repo != "UpstreamDrift" or link.ref in {"tree", "commit"}):
            continue
        targets.setdefault((link.repo, link.ref, link.commit.lower(), link.path), link)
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


Probe = Callable[[str], tuple[int, str]]


def _probe_target(link: PinnedLink, probe: Probe) -> SimpleNamespace | None:
    """Probe one target URL and classify missing targets separately from transient errors."""
    path = link.path.lstrip("/")
    if link.ref == "raw":
        url = f"https://raw.githubusercontent.com/D-sorganization/{link.repo}/{link.commit}/{path}"
    else:
        url = f"https://github.com/D-sorganization/{link.repo}/{link.ref}/{link.commit}/{path}"
    status, reason = probe(url)
    if 200 <= status < 400:
        return None
    if status in {404, 410}:
        category = "MISSING_FILE"
    elif status == 429:
        category = "RATE_LIMITED"
    else:
        category = "UPSTREAM_TRANSIENT" if status >= 500 else "REMOTE_HTTP_ERROR"
    detail = f"{link.source}:{link.line}: HTTP {status} {reason} for {link.path} at {link.commit}"
    return SimpleNamespace(
        source_file=link.source,
        source_line=link.line,
        rule_id="INV-LINK-02",
        category=category,
        url=url,
        detail=detail,
        status=status,
    )


def verify_remote_links(
    document: dict[str, Any] | Path,
    root: Path | dict[str, Any],
    fetch_path: FetchPath | None = None,
    max_workers: int = 1,
    probe: Probe | None = None,
) -> list[str] | list[SimpleNamespace]:
    """Verify each unique pinned target; ``probe`` checks blob, tree and raw URLs."""
    doc, repo_root = _document_and_root(document, root)
    require(max_workers >= 1, "max_workers must be at least 1")

    def run_all(func: Callable[[PinnedLink], Any], links: list[PinnedLink]) -> list[Any]:
        """Apply ``func`` to each link, serially when one worker is configured."""
        if max_workers == 1:
            return [func(link) for link in links]
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            return list(pool.map(func, links))

    if probe is not None:
        targets = _remote_targets(doc, repo_root, include_tree=True)
        findings = run_all(lambda link: _probe_target(link, probe), targets)
        return [item for item in findings if item is not None]
    fetch = fetch_path or _default_fetch
    findings = run_all(lambda link: _check_target(link, fetch), _remote_targets(doc, repo_root))
    return [item for item in findings if item]
