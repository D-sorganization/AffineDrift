"""UpstreamDrift implementation bridge ledger verification (#5601).

The ledger in ``data/companion/upstream_implementation_links.json`` backs PoG and GoM
chapter includes under ``articles/_includes/upstream-implementation/``.
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
from collections.abc import Callable
from pathlib import Path
from typing import Any

from scripts.pinned_https import (
    GITHUB_RAW_HOST,
    PROBE_TIMEOUT_S,
    RETRYABLE_STATUS,
    read_pinned_https,
    require_commit_sha,
)

SCHEMA = "affinedrift/upstream-implementation-links/v1"
INCLUDE_DIR = "articles/_includes/upstream-implementation"
BLOB_PATTERN = re.compile(
    r"github\.com/D-sorganization/UpstreamDrift/blob/([0-9a-f]{40})/([^\s\"')]+)"
)
INCLUDE_PATTERN = re.compile(r"\{\{<\s*include\s+([^>}]+?)\s*>\}\}")
FULL_SHA = re.compile(r"^[0-9a-f]{40}$")


def load_ledger(path: Path) -> dict[str, Any]:
    """Load and minimally validate the bridge ledger document."""
    document = json.loads(path.read_text(encoding="utf-8"))
    if document.get("schema_version") != SCHEMA:
        raise ValueError(f"unexpected schema_version: {document.get('schema_version')}")
    bridges = document.get("bridges")
    if not isinstance(bridges, list) or not bridges:
        raise ValueError("bridges must be a non-empty list")
    return document


def _normalize_include_token(raw: str) -> str:
    """Strip whitespace and optional quotes from a Quarto include token."""
    return raw.strip().strip("'\"")


def _chapter_includes(chapter_text: str, include_rel: str) -> bool:
    """Return whether the chapter references the ledger include path."""
    target = include_rel.removeprefix("articles/")
    tail = include_rel.split("articles/", 1)[-1]
    for match in INCLUDE_PATTERN.finditer(chapter_text):
        token = _normalize_include_token(match.group(1))
        if token.endswith(tail) or token.endswith(target):
            return True
    return False


def _blob_links(text: str) -> list[tuple[str, str]]:
    """Extract pinned UpstreamDrift blob URLs as (commit, path) pairs."""
    return BLOB_PATTERN.findall(text)


def verify_bridge(bridge: dict[str, Any], root: Path) -> list[str]:
    """Return human-readable findings for one ledger bridge entry."""
    findings: list[str] = []
    bridge_id = str(bridge.get("id", "?"))
    chapter = root / str(bridge["chapter"])
    include = root / str(bridge["include"])
    commit = str(bridge["commit"])
    paths = list(bridge.get("paths") or [])

    if not FULL_SHA.match(commit):
        findings.append(f"{bridge_id}: commit must be a 40-character SHA")
    if not chapter.is_file():
        findings.append(f"{bridge_id}: missing chapter {bridge['chapter']}")
        return findings
    if not include.is_file():
        findings.append(f"{bridge_id}: missing include {bridge['include']}")
        return findings

    chapter_text = chapter.read_text(encoding="utf-8")
    if not _chapter_includes(chapter_text, str(bridge["include"])):
        findings.append(f"{bridge_id}: chapter does not include {bridge['include']}")

    include_text = include.read_text(encoding="utf-8")
    linked = _blob_links(include_text)
    if not linked:
        findings.append(f"{bridge_id}: include has no pinned UpstreamDrift blob links")

    linked_paths = {path.rstrip("/") for _, path in linked}
    for required in paths:
        normalized = required.rstrip("/")
        if not any(lp == normalized or lp.startswith(f"{normalized}/") for lp in linked_paths):
            findings.append(f"{bridge_id}: include missing blob for {required}")

    for linked_commit, linked_path in linked:
        if linked_commit != commit:
            findings.append(
                f"{bridge_id}: {linked_path} uses commit {linked_commit}, ledger expects {commit}"
            )

    return findings


def verify_document(document: dict[str, Any], root: Path) -> list[str]:
    """Verify every bridge entry in the ledger."""
    findings: list[str] = []
    for bridge in document["bridges"]:
        if not isinstance(bridge, dict):
            findings.append("bridge entry must be an object")
            continue
        findings.extend(verify_bridge(bridge, root))
    return findings


def _registered_includes(document: dict[str, Any]) -> set[str]:
    """Return the include paths recorded in the ledger."""
    return {
        str(entry["include"])
        for entry in document["bridges"]
        if isinstance(entry, dict) and "include" in entry
    }


def verify_unregistered_includes(document: dict[str, Any], root: Path) -> list[str]:
    """Return findings for bridge includes that no ledger entry covers.

    Pre: ``document`` is a loaded ledger and ``root`` is the repository root.
    Post: one finding per unregistered include under the bridge include directory.
    """
    registered = _registered_includes(document)
    findings: list[str] = []
    for include in sorted((root / INCLUDE_DIR).glob("*.qmd")):
        relative = include.relative_to(root).as_posix()
        if relative not in registered:
            findings.append(f"{relative}: bridge include is not registered in the ledger")
    return findings


FetchPath = Callable[[str, str], None]
# Bounded retry for transient transport failures on the remote existence check.
REMOTE_FETCH_ATTEMPTS = 3
REMOTE_RETRY_DELAY_S = 2.0
# Consecutive unreachable paths after which verification stops issuing
# requests (Refs #6355). Without this bound a throttled host costs
# REMOTE_FETCH_ATTEMPTS sleeps x every ledger path and sleeps through
# caller timeouts (AD 6348 attempt 1, run 51684759680).
REMOTE_UNREACHABLE_LIMIT = 5


def _is_transient(error: BaseException) -> bool:
    """True for a connection reset, a timeout or a throttled host, however wrapped."""
    if isinstance(error, urllib.error.HTTPError):
        return error.code in RETRYABLE_STATUS
    if isinstance(error, urllib.error.URLError) and isinstance(error.reason, BaseException):
        return _is_transient(error.reason)
    return isinstance(error, (ConnectionError, TimeoutError))


def _fetch_with_retry(fetch: FetchPath, commit: str, path: str, retry_delay: float) -> str:
    """Return ``""`` when ``path`` exists, else a finding prefix with the last error."""
    if REMOTE_FETCH_ATTEMPTS < 1 or retry_delay < 0.0:
        raise ValueError("retry attempts must be >= 1 and retry_delay >= 0")
    for attempt in range(1, REMOTE_FETCH_ATTEMPTS + 1):
        try:
            fetch(commit, path)
            return ""
        except (OSError, ValueError, urllib.error.URLError) as error:
            if not _is_transient(error):
                return f"missing remote path ({error})"
            if attempt == REMOTE_FETCH_ATTEMPTS:
                return f"remote path unreachable after {attempt} attempts ({error})"
            time.sleep(retry_delay * attempt)
    return ""


def _default_fetch_path(commit: str, path: str) -> None:
    """Fetch one pinned UpstreamDrift path to prove it exists at ``commit``."""
    require_commit_sha(commit)
    normalized = path.lstrip("/")
    url = f"https://{GITHUB_RAW_HOST}/D-sorganization/UpstreamDrift/{commit}/{normalized}"
    # _fetch_with_retry owns the retry budget; a second layer would multiply the requests.
    read_pinned_https(url, host=GITHUB_RAW_HOST, timeout=PROBE_TIMEOUT_S, attempts=1)


def verify_remote_paths(
    document: dict[str, Any],
    *,
    fetch_path: FetchPath | None = None,
    retry_delay: float = REMOTE_RETRY_DELAY_S,
) -> list[str]:
    """Verify ledger paths exist at their pinned commits on raw.githubusercontent.com.

    A transport failure (connection reset, timeout) and a throttled or unavailable
    host (429, 5xx) are retried up to ``REMOTE_FETCH_ATTEMPTS`` times and then
    reported as unreachable; an HTTP error such as 404, or any other failure, is
    reported at once as missing.
    """
    fetch = fetch_path or _default_fetch_path
    findings: list[str] = []
    seen: set[tuple[str, str]] = set()
    consecutive_unreachable = 0
    for bridge in document["bridges"]:
        if not isinstance(bridge, dict):
            continue
        bridge_id = str(bridge.get("id", "?"))
        commit = str(bridge.get("commit", ""))
        if not FULL_SHA.match(commit):
            findings.append(f"{bridge_id}: commit must be a 40-character SHA for remote check")
            continue
        for raw_path in bridge.get("paths") or []:
            path = str(raw_path).rstrip("/")
            key = (commit, path)
            if key in seen:
                continue
            seen.add(key)
            finding = _fetch_with_retry(fetch, commit, path, retry_delay)
            if "unreachable" in finding:
                consecutive_unreachable += 1
            else:
                # Success or a definitive answer (e.g. 404): the host responded.
                consecutive_unreachable = 0
            if finding:
                findings.append(f"{bridge_id}: {finding} {path} at {commit[:8]}")
            if consecutive_unreachable >= REMOTE_UNREACHABLE_LIMIT:
                findings.append(
                    "remote verification stopped after "
                    f"{REMOTE_UNREACHABLE_LIMIT} consecutive unreachable paths "
                    "(host throttled or timing out); remaining paths unchecked"
                )
                return findings
    return findings
