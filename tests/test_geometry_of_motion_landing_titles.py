"""Pin the Geometry of Motion landing page to current chapter titles (#5606)."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUARTO = ROOT / "articles" / "The_Geometry_of_Motion" / "quarto"
MANUSCRIPT = ROOT / "articles" / "The_Geometry_of_Motion"
LANDING = QUARTO / "index.qmd"

_FRONT_MATTER = re.compile(r"^---\n(.*?)\n---", re.DOTALL)
_PAGETITLE = re.compile(r'^pagetitle:\s*"([^"]+)"\s*$', re.MULTILINE)
_TITLE = re.compile(r'^title:\s*"([^"]+)"\s*$', re.MULTILINE)
_CHAPTER_LABEL = re.compile(r"^Chapter\s+\d+[A-Za-z]?:\s+")
_MARKDOWN_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
_TEX_CHAPTER = re.compile(r"\\chapter(?:\[([^\]]+)\])?\{([^}]+)\}", re.DOTALL)


def _chapter_sources() -> list[Path]:
    """Return Volume 0 and Volume I chapter pages linked from the series landing."""
    return sorted(QUARTO.glob("vol0_ch*.qmd")) + sorted(QUARTO.glob("ch0*.qmd"))


def _strip_chapter_label(title: str) -> str:
    """Drop a leading 'Chapter N:' prefix so titles compare across sources."""
    return _CHAPTER_LABEL.sub("", title, count=1)


def _rendered_title(text: str) -> str:
    """Read the chapter title Quarto publishes for a rendered chapter page."""
    matter = _FRONT_MATTER.search(text)
    block = matter.group(1) if matter else ""
    pagetitle = _PAGETITLE.search(block)
    title = _TITLE.search(block)
    raw = pagetitle.group(1) if pagetitle else ""
    if not raw and title:
        raw = title.group(1)
    if not raw:
        raise ValueError("chapter source has no pagetitle or title")
    return _strip_chapter_label(raw)


def _manuscript_path(chapter: Path) -> Path:
    """Map a rendered chapter page to its Volume 0 or Volume I LaTeX source."""
    if chapter.name.startswith("vol0_"):
        tex_name = chapter.name.removeprefix("vol0_").replace(".qmd", ".tex")
        return MANUSCRIPT / "Volume_0" / "chapters" / tex_name
    tex_name = chapter.name.replace(".qmd", ".tex")
    return MANUSCRIPT / "Volume_I" / "chapters" / tex_name


def _manuscript_title(text: str) -> str:
    """Read the TOC title from the first LaTeX chapter command."""
    match = _TEX_CHAPTER.search(text)
    if match is None:
        raise ValueError("manuscript chapter has no \\chapter command")
    raw = match.group(1) or match.group(2)
    flattened = raw.replace("\\\\", " ").replace("\n", " ")
    flattened = flattened.replace("---", "\u2014").replace("--", "\u2013")
    return re.sub(r"\s+", " ", flattened).strip()


def _landing_title(landing: str, html_name: str) -> str | None:
    """Return the landing-page label for one chapter HTML target."""
    labels = [
        label
        for label, href in _MARKDOWN_LINK.findall(landing)
        if href.rsplit("/", maxsplit=1)[-1] == html_name
    ]
    if len(labels) != 1:
        return None
    return _strip_chapter_label(labels[0])


def _title_mismatches(landing: str) -> list[str]:
    """Compare each landing label with the rendered chapter and the manuscript."""
    mismatches: list[str] = []
    for chapter in _chapter_sources():
        rendered = _rendered_title(chapter.read_text(encoding="utf-8"))
        manuscript = _manuscript_title(_manuscript_path(chapter).read_text(encoding="utf-8"))
        linked = _landing_title(landing, f"{chapter.stem}.html")
        if rendered != manuscript:
            mismatches.append(f"{chapter.name}: rendered {rendered!r} != manuscript {manuscript!r}")
        if linked != rendered:
            mismatches.append(f"{chapter.name}: landing {linked!r} != current title {rendered!r}")
    return mismatches


def test_geometry_of_motion_landing_uses_current_chapter_titles() -> None:
    """The series landing page must list the current manuscript and HTML chapter titles."""
    mismatches = _title_mismatches(LANDING.read_text(encoding="utf-8"))
    assert not mismatches, "Geometry of Motion landing titles drifted:\n" + "\n".join(mismatches)
