"""Fail-closed allowlist of the public sources a podcast episode may use."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

SITE_PREFIX = "https://affinedrift.com"
REPO_BLOB_PREFIX = "https://github.com/D-sorganization/UpstreamDrift/blob/"
# No percent-encoding, query, fragment, userinfo, backslash or whitespace.
_PLAIN_URL = re.compile(r"https://[A-Za-z0-9._/-]+")
_SITE_PATH = re.compile(r"/[A-Za-z0-9._/-]+\.html")
_REPO_FILE = re.compile(r"[A-Za-z0-9._/-]*[A-Za-z0-9_-]")
_REPO_DIRECTORY = re.compile(r"[A-Za-z0-9._/-]*[A-Za-z0-9_-]/")
_REVISION = re.compile(r"[0-9a-f]{40}")


class AllowlistError(ValueError):
    """Raised for a malformed allowlist or a source it does not admit."""


@dataclass(frozen=True)
class SourceAllowlist:
    """Exact site pages plus UpstreamDrift documents at pinned commits."""

    site_paths: frozenset[str]
    repo_revisions: frozenset[str]
    repo_files: frozenset[str]
    repo_directories: tuple[str, ...]

    def require(self, url: str) -> None:
        """Raise ``AllowlistError`` unless ``url`` is an explicitly public source."""
        if not self._admits(url):
            raise AllowlistError(f"source is not on the public allowlist: {url!r}")

    def _admits(self, url: str) -> bool:
        """Return whether ``url`` is an explicitly allowlisted public source."""
        if not _PLAIN_URL.fullmatch(url):
            return False
        if url.startswith(REPO_BLOB_PREFIX):
            revision, _, path = url.removeprefix(REPO_BLOB_PREFIX).partition("/")
            return revision in self.repo_revisions and self._admits_repo_path(path)
        return url.startswith(SITE_PREFIX) and url.removeprefix(SITE_PREFIX) in self.site_paths

    def _admits_repo_path(self, path: str) -> bool:
        """Return whether ``path`` is an allowlisted file or directory, without ``..``."""
        if {"", ".", ".."} & set(path.split("/")):
            return False
        return path in self.repo_files or path.startswith(self.repo_directories)


def load_allowlist(path: Path) -> SourceAllowlist:
    """Load the allowlist, refusing missing keys and entries broader than intended."""
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    patterns = {
        "site_paths": _SITE_PATH,
        "repo_revisions": _REVISION,
        "repo_files": _REPO_FILE,
        "repo_directories": _REPO_DIRECTORY,
    }
    if not isinstance(raw, dict) or set(raw) != set(patterns):
        raise AllowlistError(f"{path}: expected exactly the keys {sorted(patterns)}")
    for key, pattern in patterns.items():
        entries = raw[key]
        if not isinstance(entries, list):
            raise AllowlistError(f"{path}: {key} must be a list")
        for entry in entries:
            if not isinstance(entry, str) or not pattern.fullmatch(entry):
                raise AllowlistError(f"{path}: invalid {key} entry {entry!r}")
    return SourceAllowlist(
        site_paths=frozenset(raw["site_paths"]),
        repo_revisions=frozenset(raw["repo_revisions"]),
        repo_files=frozenset(raw["repo_files"]),
        repo_directories=tuple(raw["repo_directories"]),
    )
