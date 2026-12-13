"""Keep ``docs/codemap.md`` in step with the tracked top-level directories.

The codemap's directory tables are the navigation entry point that ``AGENTS.md``
points agents to. This test fails when a tracked top-level directory has no row,
or when a row names a directory that is no longer tracked, so the map cannot
silently drift (cartographer suggestion log, 2026-09-27).
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CODEMAP_PATH = ROOT / "docs" / "codemap.md"

# A table row's first cell lists one or more backticked paths, e.g. "| `css/`, `js/` |".
_ROW_RE = re.compile(r"^\|\s*(?P<cell>`[^|]+)\|", re.MULTILINE)
_PATH_RE = re.compile(r"`([^`/]+)/`")


def codemap_directories(text: str) -> set[str]:
    """Return the top-level directory names listed in the first cell of table rows."""
    names: set[str] = set()
    for row in _ROW_RE.finditer(text):
        names.update(_PATH_RE.findall(row.group("cell")))
    return names


def tracked_top_level_directories(root: Path) -> set[str]:
    """Return non-hidden top-level directories that contain tracked files."""
    git = shutil.which("git")
    if git is None:
        pytest.skip("git is not available")
    result = subprocess.run(  # noqa: S603 -- reason: fixed argv, resolved git
        [git, "ls-files", "-z"],
        cwd=root,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        pytest.skip("not a git checkout")
    paths = [p for p in result.stdout.decode("utf-8").split("\0") if "/" in p]
    return {p.split("/", 1)[0] for p in paths if not p.startswith(".")}


def test_codemap_directories_parses_multi_path_cells() -> None:
    text = "| Path | What |\n| --- | --- |\n| `css/`, `js/` | x |\n| `src/` | y |\n"
    assert codemap_directories(text) == {"css", "js", "src"}


def test_codemap_directories_ignores_nested_and_prose_paths() -> None:
    text = "See `docs/architecture/C4.md`.\n| `src/` | uses `models/programming/` |\n"
    assert codemap_directories(text) == {"src"}


def test_codemap_lists_every_tracked_top_level_directory() -> None:
    listed = codemap_directories(CODEMAP_PATH.read_text(encoding="utf-8"))
    tracked = tracked_top_level_directories(ROOT)
    missing = sorted(tracked - listed)
    assert not missing, f"docs/codemap.md has no row for tracked directories: {missing}"


def test_codemap_lists_no_untracked_directory() -> None:
    listed = codemap_directories(CODEMAP_PATH.read_text(encoding="utf-8"))
    tracked = tracked_top_level_directories(ROOT)
    stale = sorted(listed - tracked)
    assert not stale, f"docs/codemap.md lists directories that are not tracked: {stale}"
