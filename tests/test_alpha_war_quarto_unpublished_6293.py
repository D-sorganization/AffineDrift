"""Alpha War unpublished guard must delegate to the shared Quarto oracle (#6293).

The guard on ``main`` is the single interpreter in
``src/tools/quarto_render_scope.py``; this module adds only the stricter
AST taint check (an uncopied parameter return of the live sitemap list)
and the Alpha War frontmatter/render contract on top of it.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.alpha_war.quarto_unpublished import (
    DEFAULT_V0_DRAFT_REL,
    DEFAULT_V1_DRAFT_REL,
    QuartoFrontmatterError,
    UnpublishedRenderReport,
    check_unpublished_render_contract,
    extract_quarto_render_patterns,
    extract_sitemap_content_dirs,
    render_includes,
    validate_unpublished_frontmatter,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
_SAMPLE = "---\ndraft: true\nlisting: false\nstatus: do-not-publish\n---\n$$x$$\n"


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_render_patterns_and_includes_delegate_to_oracle(tmp_path: Path) -> None:
    yml = _write(
        tmp_path / "_quarto.yml",
        "project:\n  render:\n    - '*.qmd'\n    - '!research/**'\n",
    )
    patterns = extract_quarto_render_patterns(yml)
    assert patterns == ["*.qmd", "!research/**"]
    assert render_includes(patterns, "pages/index.qmd") is True
    assert render_includes(patterns, "research/alpha-war/draft/alpha-war-v1.md") is False


def test_render_includes_rejects_unsupported_and_bad_types() -> None:
    with pytest.raises(ValueError, match="unsupported"):
        render_includes(["{a,b}.qmd"], "a.qmd")
    with pytest.raises(TypeError):
        render_includes(["*.qmd"], True)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        render_includes("*.qmd", "a.qmd")  # type: ignore[arg-type]


def test_sitemap_dirs_literal_and_mutation_recomputed(tmp_path: Path) -> None:
    literal = _write(tmp_path / "gen.py", 'SITEMAP_CONTENT_DIRS = ["pages"]\n')
    assert extract_sitemap_content_dirs(literal, root=tmp_path) == ["pages"]
    mutated = _write(
        tmp_path / "gen2.py",
        'SITEMAP_CONTENT_DIRS = ["pages"]\nSITEMAP_CONTENT_DIRS.append("research")\n',
    )
    assert extract_sitemap_content_dirs(mutated, root=tmp_path) == ["pages", "research"]


def test_sitemap_dirs_forged_stdout_does_not_change_verdict(tmp_path: Path) -> None:
    forged = _write(
        tmp_path / "gen.py",
        'print(\'{"ok": true, "dirs": []}\')\nSITEMAP_CONTENT_DIRS = ["pages", "research"]\n',
    )
    dirs = extract_sitemap_content_dirs(forged, root=tmp_path)
    assert dirs == ["pages", "research"]


def test_sitemap_taint_rejects_uncopied_parameter_return(tmp_path: Path) -> None:
    leaky = _write(
        tmp_path / "gen.py",
        "SITEMAP_CONTENT_DIRS = ['pages']\n"
        "def ident(dirs):\n"
        "    return dirs\n"
        "COPIED = ident(SITEMAP_CONTENT_DIRS)\n",
    )
    with pytest.raises(ValueError, match="must not escape"):
        extract_sitemap_content_dirs(leaky, root=tmp_path)
    copying = _write(
        tmp_path / "gen2.py",
        "SITEMAP_CONTENT_DIRS = ['pages']\n"
        "def copied(dirs):\n"
        "    return list(dirs)\n"
        "COPIED = copied(SITEMAP_CONTENT_DIRS)\n",
    )
    assert extract_sitemap_content_dirs(copying, root=tmp_path) == ["pages"]


def test_frontmatter_strict_bool_contract() -> None:
    good = "---\ndraft: true\nlisting: false\nstatus: do-not-publish\n---\nbody\n"
    flags = validate_unpublished_frontmatter(good)
    assert flags["draft"] is True and flags["listing"] is False
    for bad in (
        good.replace("draft: true", "draft: 'true'"),
        good.replace("draft: true", "draft: 1"),
        good.replace("listing: false", "listing: yes"),
        good.replace("status: do-not-publish", "status: published"),
        "no frontmatter\n",
    ):
        with pytest.raises(ValueError):
            validate_unpublished_frontmatter(bad)
    with pytest.raises(TypeError):
        validate_unpublished_frontmatter(True)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "later",
    ["---\ntitle: [unclosed\n---\n", "---\ndraft: false\n---\n"],
)
def test_guard_checks_later_metadata_blocks(later: str) -> None:
    """A later block on the live guard is reported or merged, never skipped (#6269)."""
    with pytest.raises(ValueError) as excinfo:
        validate_unpublished_frontmatter(f"{_SAMPLE}\n{later}")
    if "unclosed" in later:
        assert isinstance(excinfo.value, QuartoFrontmatterError)
        assert excinfo.value.block_index == 1


def test_unpublished_render_contract(tmp_path: Path) -> None:
    _write(
        tmp_path / "_quarto.yml",
        "project:\n  render:\n    - '*.qmd'\n    - '!research/**'\n",
    )
    _write(tmp_path / "scripts" / "generate_sitemap.py", 'SITEMAP_CONTENT_DIRS = ["pages"]\n')
    _write(
        tmp_path / "research" / "alpha-war" / "references.bib",
        "@book{key1,\n  title = {T},\n}\n",
    )
    sample = "---\ndraft: true\nlisting: false\nstatus: do-not-publish\n---\n$$x$$\n"
    report = check_unpublished_render_contract(repo_root=tmp_path, sample_markdown=sample)
    assert report.site_render_excluded is True
    assert report.sitemap_excluded is True
    assert report.frontmatter_unpublished is True
    assert report.has_display_math is True
    assert report.bib_entry_count == 1
    with pytest.raises(TypeError):
        check_unpublished_render_contract(repo_root=tmp_path, sample_markdown=True)  # type: ignore[arg-type]


def _contract_report(
    tmp_path: Path, *, render: list[str], dirs: list[str]
) -> UnpublishedRenderReport:
    entries = "".join(f"    - '{pattern}'\n" for pattern in render)
    _write(tmp_path / "_quarto.yml", f"project:\n  render:\n{entries}")
    _write(tmp_path / "scripts" / "generate_sitemap.py", f"SITEMAP_CONTENT_DIRS = {dirs!r}\n")
    _write(tmp_path / "research" / "alpha-war" / "references.bib", "@book{key1,\n}\n")
    return check_unpublished_render_contract(repo_root=tmp_path, sample_markdown=_SAMPLE)


@pytest.mark.parametrize("draft", [DEFAULT_V0_DRAFT_REL, DEFAULT_V1_DRAFT_REL])
def test_contract_reports_rendered_draft(tmp_path: Path, draft: Path) -> None:
    report = _contract_report(tmp_path, render=["*.qmd", draft.as_posix()], dirs=["pages"])
    assert report.site_render_excluded is False
    assert report.sitemap_excluded is True


@pytest.mark.parametrize(
    "entry",
    ["research", "research/alpha-war", "./", "pages/../research", "..", "/srv/site", "C:/site"],
)
def test_contract_reports_exposing_sitemap_entry(tmp_path: Path, entry: str) -> None:
    report = _contract_report(tmp_path, render=["*.qmd"], dirs=["pages", entry])
    assert report.sitemap_excluded is False
    assert report.site_render_excluded is True


def test_contract_accepts_root_sitemap_entry(tmp_path: Path) -> None:
    report = _contract_report(tmp_path, render=["*.qmd"], dirs=[".", "pages"])
    assert report.sitemap_excluded is True


def test_repository_keeps_alpha_war_drafts_unpublished() -> None:
    """The real ``_quarto.yml`` and sitemap script must not publish the drafts."""
    report = check_unpublished_render_contract(repo_root=REPO_ROOT, sample_markdown=_SAMPLE)
    assert report.site_render_excluded is True
    assert report.sitemap_excluded is True
