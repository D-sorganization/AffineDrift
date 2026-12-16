"""Quarto unpublished render and site-listing exclusion checks for Alpha War (#5370)."""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import yaml

DEFAULT_V0_DRAFT_REL: Final[Path] = Path("research/alpha-war/draft/alpha-war-v0.md")
DEFAULT_V1_DRAFT_REL: Final[Path] = Path("research/alpha-war/draft/alpha-war-v1.md")

_FRONTMATTER_RE: Final[re.Pattern[str]] = re.compile(r"^---\r?\n(.*?)\r?\n---", re.DOTALL)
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
    """Return the ``project.render`` entries of ``_quarto.yml``, ``!`` negations included."""
    if not quarto_yml.is_file():
        raise FileNotFoundError(f"missing _quarto.yml: {quarto_yml}")
    try:
        data = yaml.safe_load(quarto_yml.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ValueError(f"_quarto.yml is not valid YAML: {exc}") from exc
    project = data.get("project") if isinstance(data, dict) else None
    render = project.get("render") if isinstance(project, dict) else None
    if not isinstance(render, list) or not all(isinstance(item, str) for item in render):
        raise ValueError("_quarto.yml missing project.render list of strings")
    return list(render)


def _glob_to_regex(pattern: str) -> re.Pattern[str]:
    """Translate a Quarto render glob to a regex anchored at the project root."""
    out: list[str] = []
    i = 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pattern[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    return re.compile("".join(out) + r"\Z")


def quarto_glob_matches(pattern: str, rel_path: str) -> bool:
    """Return True when ``pattern`` would select ``rel_path`` (or a directory above it).

    ``*`` stays inside one path segment, ``**`` crosses directories, and the pattern is
    anchored at the project root. A pattern naming an ancestor directory counts as a
    match, so the check errs toward reporting a draft as rendered.
    """
    regex = _glob_to_regex(pattern.lstrip("./").rstrip("/"))
    parts = rel_path.split("/")
    candidates = ["/".join(parts[: n + 1]) for n in range(len(parts))]
    return any(regex.match(candidate) for candidate in candidates)


def render_includes(patterns: list[str], rel_path: str) -> bool:
    """Return True when the render list selects ``rel_path`` and no ``!`` pattern removes it."""
    includes = [p for p in patterns if not p.startswith("!")]
    excludes = [p[1:] for p in patterns if p.startswith("!")]
    if not any(quarto_glob_matches(p, rel_path) for p in includes):
        return False
    return not any(quarto_glob_matches(p, rel_path) for p in excludes)


def extract_sitemap_content_dirs(sitemap_script: Path) -> list[str]:
    """Return the ``SITEMAP_CONTENT_DIRS`` literal assigned in ``generate_sitemap.py``."""
    if not sitemap_script.is_file():
        raise FileNotFoundError(f"missing sitemap script: {sitemap_script}")
    tree = ast.parse(sitemap_script.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        else:
            continue
        if any(isinstance(t, ast.Name) and t.id == "SITEMAP_CONTENT_DIRS" for t in targets):
            dirs = ast.literal_eval(value)
            if isinstance(dirs, (list, tuple)) and all(isinstance(d, str) for d in dirs):
                return list(dirs)
            raise ValueError("SITEMAP_CONTENT_DIRS must be a list of strings")
    raise ValueError("generate_sitemap.py missing SITEMAP_CONTENT_DIRS")


def parse_frontmatter_flags(text: str) -> dict[str, Any]:
    """Parse the YAML frontmatter block at the top of ``text`` into a mapping."""
    match = _FRONTMATTER_RE.match(text)
    if match is None:
        raise ValueError("missing YAML frontmatter block")
    try:
        data = yaml.safe_load(match.group(1))
    except yaml.YAMLError as exc:
        raise ValueError(f"frontmatter is not valid YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("frontmatter must be a YAML mapping")
    return data


def _flag_is(actual: object, wanted: bool) -> bool:
    """Accept a YAML boolean or its quoted ``"true"``/``"false"`` spelling."""
    return actual is wanted or actual == str(wanted).lower()


def validate_unpublished_frontmatter(text: str) -> dict[str, Any]:
    """Verify ``draft: true``, ``listing: false``, and ``status: do-not-publish``."""
    flags = parse_frontmatter_flags(text)
    for key, wanted in (("draft", True), ("listing", False)):
        if not _flag_is(flags.get(key), wanted):
            raise ValueError(
                f"frontmatter {key!r} must be {str(wanted).lower()!r}, got {flags.get(key)!r}"
            )
    if flags.get("status") != "do-not-publish":
        raise ValueError(
            f"frontmatter 'status' must be 'do-not-publish', got {flags.get('status')!r}"
        )
    return flags


def check_unpublished_render_contract(
    *,
    repo_root: Path,
    sample_markdown: str | None = None,
) -> UnpublishedRenderReport:
    """Verify site exclusion, sitemap exclusion, bibliography, and draft render tokens."""
    quarto_yml = repo_root / "_quarto.yml"
    patterns = extract_quarto_render_patterns(quarto_yml)
    site_render_excluded = not any(
        render_includes(patterns, rel.as_posix())
        for rel in (DEFAULT_V0_DRAFT_REL, DEFAULT_V1_DRAFT_REL)
    )

    sitemap_py = repo_root / "scripts" / "generate_sitemap.py"
    dirs = extract_sitemap_content_dirs(sitemap_py)
    sitemap_excluded = not any(
        d.strip("./").split("/")[0] == "research" or "alpha-war" in d for d in dirs
    )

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
