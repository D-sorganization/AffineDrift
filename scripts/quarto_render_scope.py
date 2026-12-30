"""Decide whether an e2e cache miss can reuse the base commit's rendered site.

An exact head-key hit is handled by the workflow before this runs. On a miss,
restore the cache saved for the base commit — never a prefix match — and
re-render only documents whose output can change. Shared project inputs, route
adds and deletes, frontmatter edits, and binary blob changes still render the
whole site: a reuse must be provable from the text diff, and the planner
cannot prove one for a path no longer in the HEAD tree or for bytes it cannot
compare as text.
"""

from __future__ import annotations

import glob
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

MODE_FULL = "full"
MODE_INCREMENTAL = "incremental"
MODE_REUSE = "reuse"
MAX_INCREMENTAL_DOCUMENTS = 25
_MAX_LISTING_DEPTH = 16
_SENSITIVE_EXACT = frozenset({"_quarto.yml", ".quarto-version", "styles.css", "custom.scss"})
_SENSITIVE_PREFIXES = ("css/", "js/", "_includes/", "references/", "filters/")
_SENSITIVE_SUFFIXES = (".css", ".scss", ".lua", ".bib")
_LABEL_RE = re.compile(r"\{#((?:sec|fig|tbl|eq|lst|thm)-[A-Za-z0-9_-]+)\}")
_INCLUDE_RE = re.compile(r"\{\{<\s*(?:include|embed)\s+([^>\s]+)")


class ScopeError(ValueError):
    """Raised when the render scope cannot be decided or applied safely."""


@dataclass(frozen=True)
class FileChange:
    """One path in the two-dot diff from the cached base commit to HEAD."""

    path: str
    status: str
    old_path: str = ""
    old_text: str | None = None
    new_text: str | None = None
    binary: bool = False


@dataclass(frozen=True)
class RenderCatalog:
    """Quarto inputs that decide whether a path can change rendered HTML.

    ``rendered`` is resolved against the HEAD tree, so it cannot contain a
    deleted route; ``render_patterns`` keeps the ordered ``project.render``
    list (``!`` negations included) to decide membership for such paths.
    """

    rendered: frozenset[str]
    resource_patterns: tuple[str, ...]
    extra_sensitive: frozenset[str]
    render_patterns: tuple[str, ...] = ()


@dataclass(frozen=True)
class RenderScope:
    """How to produce the site for this commit from a cached base render."""

    mode: str
    documents: tuple[str, ...]

    def __post_init__(self) -> None:
        if self.mode not in {MODE_FULL, MODE_INCREMENTAL, MODE_REUSE}:
            raise ScopeError(f"unknown render mode {self.mode!r}")


def plan_render_scope(
    changes: Sequence[FileChange],
    catalog: RenderCatalog,
    sources: Mapping[str, str],
) -> RenderScope:
    """Choose full, incremental, or reuse for one diff against a cached base.

    Preconditions: ``catalog.rendered`` is the Quarto render list and
    ``sources`` holds the HEAD text of every rendered document when the
    diff is incremental. A sensitive input, a route add or delete, a binary
    change, or a frontmatter edit returns ``full``. More than
    ``MAX_INCREMENTAL_DOCUMENTS`` documents including listings also returns ``full``.
    """
    if not isinstance(catalog, RenderCatalog):
        raise ScopeError("catalog must describe the Quarto project")
    if any(_is_blocking(change, catalog) for change in changes):
        return RenderScope(MODE_FULL, ())
    edited = tuple(
        change.path
        for change in changes
        if change.path in catalog.rendered and change.status == "M"
    )
    if not edited:
        return RenderScope(MODE_REUSE, ())
    if len(edited) > MAX_INCREMENTAL_DOCUMENTS:
        return RenderScope(MODE_FULL, ())
    expanded = _with_dependents(edited, changes, sources, catalog.rendered)
    if expanded is None or len(expanded) > MAX_INCREMENTAL_DOCUMENTS:
        return RenderScope(MODE_FULL, ())
    return RenderScope(MODE_INCREMENTAL, tuple(sorted(expanded)))


def catalog_from_repo(root: Path) -> RenderCatalog:
    """Read ``_quarto.yml`` and the files its render list selects."""
    if not root.is_dir():
        raise ScopeError("repository root must be an existing directory")
    config_path = root / "_quarto.yml"
    if not config_path.is_file():
        raise ScopeError("Quarto project file is missing")
    loaded = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ScopeError("Quarto project file must be a mapping")
    project = loaded.get("project", {})
    if not isinstance(project, dict):
        raise ScopeError("Quarto project section must be a mapping")
    render = _string_list(project.get("render", []))
    return RenderCatalog(
        rendered=_select_paths(root, render),
        resource_patterns=tuple(_string_list(project.get("resources", []))),
        extra_sensitive=_extra_sensitive(root, project, loaded),
        render_patterns=tuple(render),
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Plan a cache miss or re-render the documents named by a plan."""
    from scripts.quarto_render_git import execute

    return execute(argv)


def _is_blocking(change: FileChange, catalog: RenderCatalog) -> bool:
    if change.binary:
        return True
    paths = tuple(path for path in (change.path, change.old_path) if path)
    if any(_is_sensitive(path, catalog) for path in paths):
        return True
    rendered = [path for path in paths if _is_render_path(path, catalog)]
    if not rendered:
        return False
    if change.status != "M" or change.old_path:
        return True
    return not _is_body_only(change.old_text, change.new_text)


def _is_render_path(path: str, catalog: RenderCatalog) -> bool:
    """Whether the path is a rendered route even when the HEAD glob lost it.

    Membership in the ordered ``project.render`` replay equals the last
    pattern that matches the path, which is exactly how ``_select_paths``
    builds the set from the same config. ``_quarto.yml`` itself is sensitive,
    so base and HEAD always share this pattern universe for other paths.
    """
    if path in catalog.rendered:
        return True
    eligible = False
    for pattern in catalog.render_patterns:
        exclude = pattern.startswith("!")
        if _glob_match(path, pattern[1:] if exclude else pattern):
            eligible = not exclude
    return eligible


def _is_sensitive(path: str, catalog: RenderCatalog) -> bool:
    if path in _SENSITIVE_EXACT or path in catalog.extra_sensitive:
        return True
    if path.startswith(_SENSITIVE_PREFIXES) or path.endswith(_SENSITIVE_SUFFIXES):
        return True
    return any(_glob_match(path, pattern) for pattern in catalog.resource_patterns)


def _is_body_only(old: str | None, new: str | None) -> bool:
    if old is None or new is None:
        return False
    old_meta = _frontmatter(old)
    return old_meta is not None and old_meta == _frontmatter(new)


def _frontmatter(text: str) -> str | None:
    if type(text) is not str:
        raise TypeError("document must be a string")
    if "\x00" in text:
        raise ScopeError("document contains a NUL character")
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return ""
    for index, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            return "".join(lines[: index + 1])
    return None


def _has_listing(text: str) -> bool:
    """Refresh listing pages so Quarto 1.8.26 rebuilds their global index entries."""
    header = _frontmatter(text)
    if not header or ("listing" not in header and "\\" not in header):
        return False
    try:
        metadata = yaml.safe_load("".join(header.splitlines(keepends=True)[1:-1]))
    except (yaml.YAMLError, RecursionError, ValueError, OverflowError):
        # Quarto-specific YAML tags can prevent parsing. Refresh conservatively.
        return True
    if not isinstance(metadata, dict):
        return False
    value = metadata.get("listing")
    if isinstance(value, list):
        return any(_listing_entry(item) for item in value) or _unsafe_nesting(value)
    return value is True or _listing_entry(value)


def _listing_entry(value: object) -> bool:
    if isinstance(value, str):
        return bool(value.strip())
    return isinstance(value, dict) and bool(value) and value.get("enabled") is not False


def _unsafe_nesting(value: list[object]) -> bool:
    """Refresh on cycles or excessive nesting, allowing shared inactive aliases."""
    stack = [(value, 1)]
    ancestors: set[int] = set()
    finished: set[int] = set()
    while stack:
        node, depth = stack.pop()
        key = id(node)
        if depth == 0:
            ancestors.remove(key)
            finished.add(key)
        elif key in ancestors or depth > _MAX_LISTING_DEPTH:
            return True
        elif key not in finished:
            ancestors.add(key)
            stack.append((node, 0))
            stack.extend((item, depth + 1) for item in node if isinstance(item, list))
    return False


def _with_dependents(
    edited: Sequence[str],
    changes: Sequence[FileChange],
    sources: Mapping[str, str],
    rendered: frozenset[str],
) -> set[str] | None:
    by_path = {change.path: change for change in changes}
    labels: set[str] = set()
    for path in edited:
        change = by_path.get(path)
        if sources.get(path) is None:
            return None
        if change is None or change.old_text is None or change.new_text is None:
            return None
        labels.update(_changed_labels(change.old_text, change.new_text))
    selected = set(edited)
    pending: dict[str, str] = {}
    for path in rendered.difference(selected):
        text = sources.get(path)
        if text is None:
            return None
        if _has_listing(text):
            selected.add(path)
            labels.update(_label_lines(text))
        else:
            pending[path] = text
    # Each nonterminal pass adds at least one previously unselected document.
    for _ in range(len(pending) + 1):
        added = {
            path for path, text in pending.items() if _references(text, path, selected, labels)
        }
        if not added:
            return selected
        selected.update(added)
        for path in added:
            del pending[path]
    return None


def _changed_labels(old: str, new: str) -> set[str]:
    before = _label_lines(old)
    after = _label_lines(new)
    return {label for label in set(before) | set(after) if before.get(label) != after.get(label)}


def _label_lines(text: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for line in text.splitlines():
        for match in _LABEL_RE.finditer(line):
            found[match.group(1)] = line.strip()
    return found


def _references(text: str, source: str, targets: set[str], labels: set[str]) -> bool:
    if any(f"@{label}" in text or f"#{label}" in text for label in labels):
        return True
    return any(
        _resolve_include(source, raw.strip("\"'")) in targets for raw in _INCLUDE_RE.findall(text)
    )


def _resolve_include(source: str, raw: str) -> str | None:
    if not raw or raw.startswith(("/", "\\")):
        return None
    parts = [*Path(source).parent.parts, *Path(raw).parts]
    normalized: list[str] = []
    for part in parts:
        if part in ("", "."):
            continue
        if part == "..":
            if not normalized:
                return None
            normalized.pop()
            continue
        normalized.append(part)
    return "/".join(normalized)


def _select_paths(root: Path, patterns: Sequence[str]) -> frozenset[str]:
    selected: set[str] = set()
    for pattern in patterns:
        exclude = pattern.startswith("!")
        matched = _files_for_pattern(root, pattern[1:] if exclude else pattern)
        if exclude:
            selected.difference_update(matched)
        else:
            selected.update(matched)
    return frozenset(selected)


def _files_for_pattern(root: Path, pattern: str) -> set[str]:
    if pattern.startswith(("/", "\\")) or ".." in Path(pattern).parts:
        raise ScopeError("render pattern must stay inside the repository")
    matches: set[str] = set()
    for hit in glob.glob(pattern, root_dir=root, recursive=True):
        candidate = root / hit
        if candidate.is_file():
            matches.add(candidate.relative_to(root).as_posix())
    return matches


def _extra_sensitive(
    root: Path, project: Mapping[str, object], config: Mapping[str, object]
) -> frozenset[str]:
    found: set[str] = set()
    for command in _string_list(project.get("post-render", [])):
        found.update(_command_paths(root, command))
    for item in _string_list(config.get("filters", [])):
        if (root / item).is_file():
            found.add(item.replace("\\", "/"))
    return frozenset(found)


def _command_paths(root: Path, command: str) -> set[str]:
    found: set[str] = set()
    for token in command.split():
        if token.startswith("-"):
            continue
        relative = token.replace("\\", "/")
        if (root / relative).is_file():
            found.add(relative)
    return found


def _string_list(value: object) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or any(not isinstance(item, str) or not item for item in value):
        raise ScopeError("Quarto path list must contain non-empty strings")
    return list(value)


def _glob_match(path: str, pattern: str) -> bool:
    if pattern.endswith("/"):
        prefix = pattern.rstrip("/")
        return path == prefix or path.startswith(prefix + "/")
    return _pattern_regex(pattern).fullmatch(path) is not None


@lru_cache(maxsize=128)
def _pattern_regex(pattern: str) -> re.Pattern[str]:
    parts: list[str] = []
    index = 0
    while index < len(pattern):
        if pattern.startswith("**/", index):
            parts.append("(?:.*/)?")
            index += 3
            continue
        if pattern.startswith("**", index):
            parts.append(".*")
            index += 2
            continue
        char = pattern[index]
        if char == "*":
            parts.append("[^/]*")
        elif char == "?":
            parts.append("[^/]")
        else:
            parts.append(re.escape(char))
        index += 1
    return re.compile("".join(parts) + r"\Z")


if __name__ == "__main__":
    raise SystemExit(main())
