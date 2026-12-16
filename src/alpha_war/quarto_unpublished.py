"""Quarto unpublished render and site-listing exclusion checks for Alpha War (#5370)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Final

DEFAULT_V0_DRAFT_REL: Final[Path] = Path("research/alpha-war/draft/alpha-war-v0.md")
DEFAULT_V1_DRAFT_REL: Final[Path] = Path("research/alpha-war/draft/alpha-war-v1.md")

_FRONTMATTER_RE: Final[re.Pattern[str]] = re.compile(r"^---\n(.*?)\n---", re.DOTALL)
_DISPLAY_MATH_RE: Final[re.Pattern[str]] = re.compile(r"\$\$.+?\$\$", re.DOTALL)
_CALLOUT_RE: Final[re.Pattern[str]] = re.compile(r"^:::\s*\{\.callout-[a-z]+\}", re.MULTILINE)
_TABLE_RE: Final[re.Pattern[str]] = re.compile(r"^\|.+\|\n\|[\s:-]+\|", re.MULTILINE)
_BIB_ENTRY_RE: Final[re.Pattern[str]] = re.compile(r"^@\w+\{([^,\s]+),", re.MULTILINE)


@dataclass(frozen=True)
class UnpublishedRenderReport:
    """Result of verifying unpublished Quarto render and site-listing guardrails."""

    site_render_excluded: bool
    sitemap_excluded: bool
    frontmatter_unpublished: bool
    has_display_math: bool
    has_callout: bool
    has_markdown_table: bool
    bib_entry_count: int


def extract_quarto_render_patterns(quarto_yml: Path) -> list[str]:
    """Return include patterns from ``project.render`` in ``_quarto.yml``."""
    if not quarto_yml.is_file():
        raise FileNotFoundError(f"missing _quarto.yml: {quarto_yml}")
    text = quarto_yml.read_text(encoding="utf-8")
    if "\n  render:\n" not in text:
        raise ValueError("_quarto.yml missing project.render section")
    block = text.split("\n  render:\n", 1)[1].split("\n  resources:", 1)[0]
    return re.findall(r'^\s+- "([^"!][^"]*)"', block, re.MULTILINE)


def extract_sitemap_content_dirs(sitemap_script: Path) -> list[str]:
    """Return ``SITEMAP_CONTENT_DIRS`` parsed from ``scripts/generate_sitemap.py``."""
    if not sitemap_script.is_file():
        raise FileNotFoundError(f"missing sitemap script: {sitemap_script}")
    text = sitemap_script.read_text(encoding="utf-8")
    if "SITEMAP_CONTENT_DIRS = [" not in text:
        raise ValueError("generate_sitemap.py missing SITEMAP_CONTENT_DIRS")
    body = text.split("SITEMAP_CONTENT_DIRS = [", 1)[1].split("]", 1)[0]
    return re.findall(r'"([^"]*)"', body)


def parse_frontmatter_flags(text: str) -> dict[str, str]:
    """Parse key/value pairs from YAML frontmatter at the top of ``text``."""
    match = _FRONTMATTER_RE.match(text)
    if match is None:
        raise ValueError("missing YAML frontmatter block")
    flags: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            key, val = line.split(":", 1)
            flags[key.strip()] = val.strip()
    return flags


def validate_unpublished_frontmatter(text: str) -> dict[str, str]:
    """Verify ``draft: true``, ``listing: false``, and ``status: do-not-publish``."""
    flags = parse_frontmatter_flags(text)
    expected = {
        "draft": "true",
        "listing": "false",
        "status": "do-not-publish",
    }
    for key, req in expected.items():
        actual = flags.get(key)
        if actual != req:
            raise ValueError(f"frontmatter {key!r} must be {req!r}, got {actual!r}")
    return flags


def check_unpublished_render_contract(
    *,
    repo_root: Path,
    sample_markdown: str | None = None,
) -> UnpublishedRenderReport:
    """Verify site exclusion, sitemap exclusion, bibliography, and draft render tokens."""
    quarto_yml = repo_root / "_quarto.yml"
    patterns = extract_quarto_render_patterns(quarto_yml)
    yml_text = quarto_yml.read_text(encoding="utf-8")
    site_render_excluded = (
        "research/alpha-war" not in yml_text
        and not any(DEFAULT_V0_DRAFT_REL.match(p) for p in patterns)
        and not any(DEFAULT_V1_DRAFT_REL.match(p) for p in patterns)
    )

    sitemap_py = repo_root / "scripts" / "generate_sitemap.py"
    dirs = extract_sitemap_content_dirs(sitemap_py)
    sitemap_excluded = "research" not in dirs and not any("alpha-war" in d for d in dirs)

    bib_path = repo_root / "research" / "alpha-war" / "references.bib"
    if not bib_path.is_file():
        raise FileNotFoundError(f"missing bibliography: {bib_path}")
    bib_keys = _BIB_ENTRY_RE.findall(bib_path.read_text(encoding="utf-8"))

    target_text = sample_markdown
    if target_text is None:
        for rel in (DEFAULT_V1_DRAFT_REL, DEFAULT_V0_DRAFT_REL):
            candidate = repo_root / rel
            if candidate.is_file():
                target_text = candidate.read_text(encoding="utf-8")
                break
    if target_text is None:
        raise ValueError("no draft markdown provided or found on disk")

    validate_unpublished_frontmatter(target_text)
    return UnpublishedRenderReport(
        site_render_excluded=site_render_excluded,
        sitemap_excluded=sitemap_excluded,
        frontmatter_unpublished=True,
        has_display_math=_DISPLAY_MATH_RE.search(target_text) is not None,
        has_callout=_CALLOUT_RE.search(target_text) is not None,
        has_markdown_table=_TABLE_RE.search(target_text) is not None,
        bib_entry_count=len(bib_keys),
    )
