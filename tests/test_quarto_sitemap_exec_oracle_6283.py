"""The sitemap exec oracle must contain the script, scrub env and pin cwd (#6283).

Follow-up to #6211: the oracle executes the scanned script, so the resolved script must
lie under a resolved root (default: the repository root) before any read or execution,
and the child interpreter gets an allowlisted environment with ``cwd=root`` — never the
caller's secrets (CI tokens included) or the caller's working directory.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest

from src.tools.quarto_render_scope import sitemap_content_dirs

REPO_ROOT = Path(__file__).resolve().parents[1]
_PROBE_VAR = "AD6283_TEST__PROBE_VAR"

_LITERAL = 'SITEMAP_CONTENT_DIRS = ["pages"]\n'
_NON_LITERAL = 'SITEMAP_CONTENT_DIRS = ["pages"]\nSITEMAP_CONTENT_DIRS += []\n'


def _write(directory: Path, name: str, source: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text(source, encoding="utf-8")
    return path


def test_script_outside_root_is_refused_before_execution(tmp_path: Path) -> None:
    """A script outside ``root`` raises ValueError and its import-time marker never runs."""
    root = tmp_path / "root"
    outside = tmp_path / "outside"
    marker = tmp_path / "executed.txt"
    script = _write(
        outside,
        "generate_sitemap.py",
        f"from pathlib import Path\nPath({str(marker)!r}).write_text('ran')\n"
        'SITEMAP_CONTENT_DIRS = ["pages"]\nSITEMAP_CONTENT_DIRS += []\n',
    )
    with pytest.raises(ValueError, match="outside"):
        sitemap_content_dirs(script, root=root)
    assert not marker.exists()


def test_literal_script_outside_root_is_refused_before_read(tmp_path: Path) -> None:
    """Containment precedes even the static literal path: outside scripts are refused."""
    root = tmp_path / "root"
    root.mkdir()
    script = _write(tmp_path / "outside", "generate_sitemap.py", _LITERAL)
    with pytest.raises(ValueError, match="outside"):
        sitemap_content_dirs(script, root=root)


def test_symlink_escaping_root_is_refused(tmp_path: Path) -> None:
    """A symlink inside root that resolves outside it is refused, not executed."""
    root = tmp_path / "root"
    root.mkdir()
    target = _write(tmp_path / "outside", "generate_sitemap.py", _NON_LITERAL)
    link = root / "generate_sitemap.py"
    link.symlink_to(target)
    with pytest.raises(ValueError, match="outside"):
        sitemap_content_dirs(link, root=root)


def test_default_root_is_the_repository_root(tmp_path: Path) -> None:
    """With no explicit root, a script outside the repository root is refused."""
    script = _write(tmp_path, "generate_sitemap.py", _NON_LITERAL)
    with pytest.raises(ValueError, match="outside"):
        sitemap_content_dirs(script)


def test_child_environment_is_scrubbed_and_cwd_is_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The child sees no parent secret, keeps allowlisted PATH, and runs with cwd=root."""
    monkeypatch.setenv(_PROBE_VAR, "leaked")
    monkeypatch.setenv("PATH", os.environ.get("PATH", ""))
    root = tmp_path / "root"
    script = _write(
        root,
        "generate_sitemap.py",
        "import os\n"
        f"SITEMAP_CONTENT_DIRS = [os.environ.get({_PROBE_VAR!r}, 'absent'),\n"
        "                        'path' if os.environ.get('PATH') else 'no-path',\n"
        "                        os.getcwd()]\n",
    )
    result = sitemap_content_dirs(script, root=root)
    assert result[0] == "absent"
    assert result[1] == "path"
    assert Path(result[2]).resolve() == root.resolve()


def test_script_inside_root_still_executes(tmp_path: Path) -> None:
    """Containment does not block the honest in-root oracle path."""
    root = tmp_path / "root"
    script = _write(root, "generate_sitemap.py", _NON_LITERAL)
    assert sitemap_content_dirs(script, root=root) == ["pages"]


def test_root_must_be_a_path(tmp_path: Path) -> None:
    """A non-Path root is a TypeError naming the argument, like the script contract."""
    script = _write(tmp_path, "generate_sitemap.py", _NON_LITERAL)
    bad: Any = str(tmp_path)
    with pytest.raises(TypeError, match="root must be a Path"):
        sitemap_content_dirs(script, root=bad)


def test_repo_sitemap_script_is_inside_the_default_root() -> None:
    """The live repo script stays reachable under the default repository root."""
    dirs = sitemap_content_dirs(REPO_ROOT / "scripts" / "generate_sitemap.py")
    assert "research" not in dirs
