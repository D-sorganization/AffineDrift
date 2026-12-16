"""Read Quarto render scope and sitemap directories without regex or string splitting.

Shared by the "stays unpublished" contract tests so each one asks the same question the
same way: would ``_quarto.yml`` render this path, and would the sitemap list its directory.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import yaml


def render_patterns(quarto_yml: Path) -> list[str]:
    """Return the ``project.render`` entries of ``quarto_yml``, ``!`` negations included.

    Raises:
        FileNotFoundError: ``quarto_yml`` does not exist.
        ValueError: the file is not valid YAML or has no ``project.render`` list of strings.
    """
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
    """Return True when ``pattern`` selects ``rel_path`` or a directory above it.

    ``*`` stays inside one path segment, ``**`` crosses directories, and the pattern is
    anchored at the project root. A pattern naming an ancestor directory counts as a
    match, so the check errs toward reporting a page as rendered.
    """
    regex = _glob_to_regex(pattern.removeprefix("./").rstrip("/"))
    parts = rel_path.split("/")
    return any(regex.match("/".join(parts[: n + 1])) for n in range(len(parts)))


def render_includes(patterns: list[str], rel_path: str) -> bool:
    """Return True when the render list selects ``rel_path`` and no ``!`` pattern removes it."""
    includes = [p for p in patterns if not p.startswith("!")]
    excludes = [p[1:] for p in patterns if p.startswith("!")]
    if not any(quarto_glob_matches(p, rel_path) for p in includes):
        return False
    return not any(quarto_glob_matches(p, rel_path) for p in excludes)


def sitemap_content_dirs(sitemap_script: Path) -> list[str]:
    """Return the ``SITEMAP_CONTENT_DIRS`` literal assigned in ``sitemap_script``.

    Raises:
        FileNotFoundError: ``sitemap_script`` does not exist.
        ValueError: the constant is missing or is not a list or tuple of strings.
    """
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
