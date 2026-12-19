"""Read Quarto render scope and sitemap directories without regex or string splitting.

Shared by the "stays unpublished" contract tests so each one asks the same question the
same way: would ``_quarto.yml`` render this path, and would the sitemap list its directory.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import yaml

#: Glob syntax this matcher does not implement (brace, bracket, extglob, escape). Quarto
#: expands them, so a pattern using one is refused instead of silently missing a page.
_UNSUPPORTED_GLOB_CHARS = frozenset("{}[]()\\")
#: Characters that make Quarto's auto mode treat an entry as a glob (``**/`` prefixed).
_GLOB_CHARS = frozenset("*?")
#: Entries that name the project root, so they render every page.
_ROOT_PATTERNS = frozenset({".", "./", "/"})


def render_patterns(quarto_yml: Path) -> list[str]:
    """Return the ``project.render`` entries of ``quarto_yml``, ``!`` negations included.

    Raises:
        FileNotFoundError: ``quarto_yml`` does not exist.
        TypeError: ``quarto_yml`` is not a ``Path``.
        ValueError: the file is not valid YAML or has no ``project.render`` list of strings.
    """
    if not isinstance(quarto_yml, Path):
        raise TypeError(f"quarto_yml must be a Path, got {type(quarto_yml).__name__}")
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


def _require_rel_path(rel_path: object) -> str:
    """Return ``rel_path`` when it is a non-empty str; raise otherwise."""
    if not isinstance(rel_path, str):
        raise TypeError(f"rel_path must be a str, got {type(rel_path).__name__}")
    if not rel_path:
        raise ValueError("rel_path must be a non-empty relative path")
    return rel_path


def _full_glob(pattern: str, *, smart: bool) -> str | None:
    """Return ``pattern`` as a root-relative glob the way Quarto's ``toFullGlob`` does.

    ``None`` means the pattern names the project root (``.``, ``./``, ``/``) and selects
    everything. A leading ``/`` anchors at the root; otherwise a smart pattern (every
    exclude, and an include containing glob characters in Quarto's ``auto`` mode) is
    prefixed with ``**/`` so it matches at any depth. A literal include stays anchored.

    Raises:
        TypeError: ``pattern`` is not a str.
        ValueError: ``pattern`` is empty, has a doubled separator or uses glob syntax this
            matcher does not implement.
    """
    if not isinstance(pattern, str):
        raise TypeError(f"render patterns must be str, got {type(pattern).__name__}")
    if pattern in _ROOT_PATTERNS:
        return None
    if not pattern or "//" in pattern or _UNSUPPORTED_GLOB_CHARS.intersection(pattern):
        raise ValueError(f"unsupported Quarto render glob {pattern!r}")
    body = pattern.removeprefix("./").rstrip("/")
    if body.startswith("/"):
        return body[1:]
    if smart or _GLOB_CHARS.intersection(body):
        return f"**/{body}"
    return body


def _matches(full_glob: str | None, rel_path: str) -> bool:
    """Return True when ``full_glob`` selects ``rel_path`` or a directory above it."""
    if full_glob is None:
        return True
    regex = _glob_to_regex(full_glob)
    parts = rel_path.split("/")
    return any(regex.match("/".join(parts[: n + 1])) for n in range(len(parts)))


def quarto_glob_matches(pattern: str, rel_path: str) -> bool:
    """Return True when the include ``pattern`` selects ``rel_path`` or a directory above it.

    Mirrors Quarto's ``auto`` mode: a glob not starting with ``/`` matches at any depth, a
    literal path is anchored at the project root, and ``.``/``./``/``/`` select every page.
    ``*`` stays inside one path segment and ``**`` crosses directories. A pattern naming an
    ancestor directory counts as a match, so the check errs toward reporting "rendered".
    Unsupported glob syntax raises ``ValueError`` rather than reporting a miss.
    """
    return _matches(_full_glob(pattern, smart=False), _require_rel_path(rel_path))


def render_includes(patterns: list[str], rel_path: str) -> bool:
    """Return True when the render list selects ``rel_path`` and no ``!`` pattern removes it.

    Includes follow Quarto's ``auto`` mode and excludes are always smart (``**/``
    prefixed unless they start with ``/``), as in Quarto's ``resolvePathGlobs``.

    Raises:
        TypeError: ``patterns`` is not a list of str, or ``rel_path`` is not a str.
        ValueError: ``rel_path`` is empty or a pattern uses unsupported glob syntax.
    """
    if not isinstance(patterns, list):
        raise TypeError(f"patterns must be a list of str, got {type(patterns).__name__}")
    if not all(isinstance(p, str) for p in patterns):
        raise TypeError(f"patterns must be a list of str, got {patterns!r}")
    path = _require_rel_path(rel_path)
    includes = [_full_glob(p, smart=False) for p in patterns if not p.startswith("!")]
    excludes = [_full_glob(p[1:], smart=True) for p in patterns if p.startswith("!")]
    if not any(_matches(glob, path) for glob in includes):
        return False
    return not any(_matches(glob, path) for glob in excludes)


def sitemap_content_dirs(sitemap_script: Path) -> list[str]:
    """Return the ``SITEMAP_CONTENT_DIRS`` literal assigned in ``sitemap_script``.

    Raises:
        FileNotFoundError: ``sitemap_script`` does not exist.
        TypeError: ``sitemap_script`` is not a ``Path``.
        ValueError: the constant is missing or is not a list or tuple of strings.
    """
    if not isinstance(sitemap_script, Path):
        raise TypeError(f"sitemap_script must be a Path, got {type(sitemap_script).__name__}")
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
