"""The sitemap exec oracle must stay inside its root and hide the caller's secrets (#6283)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest

from src.tools.quarto_render_scope import sitemap_content_dirs


def _script(directory: Path, source: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    script = directory / "generate_sitemap.py"
    script.write_text(source, encoding="utf-8")
    return script


@pytest.mark.parametrize(
    "source",
    ['SITEMAP_CONTENT_DIRS = ["pages"]\n', 'raise SystemExit("executed")\n'],
    ids=["static-literal", "executed"],
)
def test_script_outside_root_is_refused_before_it_runs(tmp_path: Path, source: str) -> None:
    script = _script(tmp_path / "outside", source)
    (tmp_path / "root").mkdir()
    with pytest.raises(ValueError, match="outside root"):
        sitemap_content_dirs(script, root=tmp_path / "root")


def test_default_root_is_the_repository(tmp_path: Path) -> None:
    script = _script(tmp_path, 'SITEMAP_CONTENT_DIRS = ["pages"]\n')
    with pytest.raises(ValueError, match="outside root"):
        sitemap_content_dirs(script)


def test_parent_traversal_out_of_root_is_refused(tmp_path: Path) -> None:
    _script(tmp_path / "outside", 'SITEMAP_CONTENT_DIRS = ["pages"]\n')
    (tmp_path / "root").mkdir()
    sneaky = tmp_path / "root" / ".." / "outside" / "generate_sitemap.py"
    with pytest.raises(ValueError, match="outside root"):
        sitemap_content_dirs(sneaky, root=tmp_path / "root")


def test_symlink_escaping_root_is_refused_before_it_runs(tmp_path: Path) -> None:
    marker = tmp_path / "executed.marker"
    target = _script(
        tmp_path / "outside",
        "from pathlib import Path\n"
        f"Path({str(marker)!r}).write_text('ran', encoding='utf-8')\n"
        "SITEMAP_CONTENT_DIRS = ['pages']\n",
    )
    root = tmp_path / "root"
    root.mkdir()
    link = root / "generate_sitemap.py"
    try:
        link.symlink_to(target)
    except OSError as exc:  # Windows without Developer Mode
        pytest.skip(f"symlink creation is not permitted here: {exc}")

    with pytest.raises(ValueError, match="outside root"):
        sitemap_content_dirs(link, root=root)
    assert not marker.exists(), "the escaping script ran before it was refused"

    # Positive control: the same script does run, and leaves the marker, once contained.
    assert sitemap_content_dirs(target, root=target.parent) == ["pages"]
    assert marker.exists()


def test_root_must_be_a_path(tmp_path: Path) -> None:
    script = _script(tmp_path, 'SITEMAP_CONTENT_DIRS = ["pages"]\n')
    bad: Any = str(tmp_path)
    with pytest.raises(TypeError, match="root"):
        sitemap_content_dirs(script, root=bad)


def test_child_sees_no_caller_secrets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("GH_TOKEN", "GITHUB_TOKEN", "PROBE_SECRET"):
        monkeypatch.setenv(name, "probe-value")
    script = _script(
        tmp_path,
        "import os\n"
        "SITEMAP_CONTENT_DIRS = [n for n in ('GH_TOKEN', 'GITHUB_TOKEN', 'PROBE_SECRET')"
        " if n in os.environ]\n",
    )
    assert sitemap_content_dirs(script, root=tmp_path) == []


def test_child_runs_in_root_not_the_callers_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    script = _script(
        tmp_path / "root" / "scripts",
        "import os\nSITEMAP_CONTENT_DIRS = [os.getcwd()]\n",
    )
    (tmp_path / "elsewhere").mkdir()
    monkeypatch.chdir(tmp_path / "elsewhere")
    [seen] = sitemap_content_dirs(script, root=tmp_path / "root")
    assert os.path.samefile(seen, tmp_path / "root")
