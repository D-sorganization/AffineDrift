"""Alpha War unpublished guard on the shared Quarto oracle (#6293, supersede option).

Render-glob and sitemap answers come only from
``src.tools.quarto_render_scope`` -- the one interpreter every other
"stays unpublished" test uses. This module adds no second glob/sitemap
parser; its only new mechanism is the AST taint check in
``quarto_unpublished_flow`` (rejecting a helper that returns the live
``SITEMAP_CONTENT_DIRS`` list uncopied), layered over the oracle.
"""

from __future__ import annotations

import ast
import math
import posixpath
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import yaml

from src.alpha_war.quarto_unpublished_flow import (
    GuardTooDeepError,
    reject_uncopied_parameter_returns,
)
from src.tools.quarto_render_scope import (
    render_includes as _oracle_render_includes,
)
from src.tools.quarto_render_scope import (
    render_patterns,
    sitemap_content_dirs,
)

__all__ = [
    "DEFAULT_V0_DRAFT_REL",
    "DEFAULT_V1_DRAFT_REL",
    "UnpublishedRenderReport",
    "check_unpublished_render_contract",
    "extract_quarto_render_patterns",
    "extract_sitemap_content_dirs",
    "parse_frontmatter_flags",
    "render_includes",
    "validate_unpublished_frontmatter",
]

DEFAULT_V0_DRAFT_REL: Final[Path] = Path("research/alpha-war/draft/alpha-war-v0.md")
DEFAULT_V1_DRAFT_REL: Final[Path] = Path("research/alpha-war/draft/alpha-war-v1.md")
_SITEMAP_NAME: Final = "SITEMAP_CONTENT_DIRS"
_BOM: Final[str] = "\ufeff"
_CLOSE_FENCES: Final[frozenset[str]] = frozenset({"---", "..."})
_LINE_SPLIT_RE: Final[re.Pattern[str]] = re.compile(r"\r\n|\n|\r")
_MAX_NESTING_DEPTH: Final[int] = 32
_DISPLAY_MATH_RE: Final[re.Pattern[str]] = re.compile(r"\$\$.+?\$\$", re.DOTALL)
_CALLOUT_RE: Final[re.Pattern[str]] = re.compile(r"^:::\s*\{\.callout-[a-z]+\}", re.MULTILINE)
_TABLE_RE: Final[re.Pattern[str]] = re.compile(r"^\|.+\|\n\|[\s:-]+\|", re.MULTILINE)
_BIB_ENTRY_RE: Final[re.Pattern[str]] = re.compile(r"^@\w+\{([^,\s]+),", re.MULTILINE)
_WINDOWS_DRIVE_RE: Final[re.Pattern[str]] = re.compile(r"^[A-Za-z]:")


@dataclass(frozen=True)
class UnpublishedRenderReport:
    """Result of verifying the Alpha War unpublished render contract."""

    site_render_excluded: bool
    sitemap_excluded: bool
    frontmatter_unpublished: bool
    has_display_math: bool
    has_callout: bool
    has_markdown_table: bool
    bib_entry_count: int


def extract_quarto_render_patterns(quarto_yml: Path) -> list[str]:
    """Return ``project.render`` entries via the shared oracle."""
    return render_patterns(quarto_yml)


def render_includes(patterns: list[str], rel_path: str) -> bool:
    """Return True when the shared oracle's render list selects ``rel_path``."""
    return _oracle_render_includes(patterns, rel_path)


def extract_sitemap_content_dirs(sitemap_script: Path, *, root: Path | None = None) -> list[str]:
    """Return sitemap dirs from the oracle, after the stricter taint check.

    Raises:
        TypeError: ``sitemap_script``/``root`` is not a ``Path`` (bool included).
        FileNotFoundError: ``sitemap_script`` does not exist.
        ValueError: a helper returns the live list uncopied, or the oracle refuses.
    """
    if not isinstance(sitemap_script, Path):
        raise TypeError(f"sitemap_script must be a Path, got {type(sitemap_script).__name__}")
    if root is not None and not isinstance(root, Path):
        raise TypeError(f"root must be a Path, got {type(root).__name__}")
    if not sitemap_script.is_file():
        raise FileNotFoundError(f"missing sitemap script: {sitemap_script}")
    try:
        tree = ast.parse(sitemap_script.read_text(encoding="utf-8"))
    except SyntaxError as exc:
        raise ValueError(f"sitemap script is not valid Python: {exc}") from exc
    except RecursionError as exc:
        raise GuardTooDeepError("sitemap script nests too deeply to audit") from exc
    reject_uncopied_parameter_returns(tree, frozenset({_SITEMAP_NAME}), _SITEMAP_NAME)
    kwargs = {} if root is None else {"root": root}
    return sitemap_content_dirs(sitemap_script, **kwargs)


def _sitemap_dir_exposes_draft(entry: str) -> bool:
    """Return True when a sitemap entry reaches the draft tree or escapes root."""
    path = entry.replace("\\", "/")
    if posixpath.isabs(path) or _WINDOWS_DRIVE_RE.match(path):
        return True
    parts: list[str] = []
    for segment in path.split("/"):
        if segment in ("", "."):
            continue
        if segment == "..":
            if parts:
                parts.pop()
            else:
                return True
        else:
            parts.append(segment.casefold().rstrip(". "))
    if not parts:
        return entry != "."
    joined = "/".join(parts)
    return parts[0] == "research" or "alpha-war" in joined


def _frontmatter_content(text: str) -> str:
    """Return the YAML text of the block opening at the document start.

    A leading BOM is stripped and CRLF counts as a line ending. The first
    column-0 ``---``/``...`` line closes the block, so body rules and later
    blocks stay body. ``<!--`` has no meaning here: YAML reads it as plain
    text in quoted strings and comments. An empty block returns ``""``
    (distinct from an absent block, which raises the missing error).

    Raises:
        ValueError: No opening fence at position 0, or no closing fence.
    """
    lines = _LINE_SPLIT_RE.split(text.removeprefix(_BOM))
    if not lines or lines[0].rstrip(" \t") != "---":
        raise ValueError("missing YAML frontmatter block")
    collected: list[str] = []
    for line in lines[1:]:
        if line.rstrip(" \t") in _CLOSE_FENCES:
            return "\n".join(collected) + ("\n" if collected else "")
        collected.append(line)
    raise ValueError("unterminated YAML frontmatter block")


def _reject_duplicate_keys(content: str) -> None:
    """Refuse a repeated key instead of ``safe_load`` last-wins (#6303).

    A reader sees the first value while ``safe_load`` keeps the last, so
    a duplicate is a forged-record shape the guard must not merge.
    """
    try:
        node = yaml.compose(content)
    except (yaml.YAMLError, RecursionError) as exc:
        raise ValueError(f"frontmatter is not valid YAML: {exc}") from exc
    # Walk every mapping, not just the top level: a nested last-wins merge
    # is the same forged-record shape. ``visited`` stops alias cycles.
    pending: list[yaml.Node] = [node] if node is not None else []
    visited: set[int] = set()
    while pending:
        current = pending.pop()
        if id(current) in visited:
            continue
        visited.add(id(current))
        if isinstance(current, yaml.MappingNode):
            seen: set[tuple[str, str]] = set()
            for key_node, value_node in current.value:
                if isinstance(key_node, yaml.ScalarNode):
                    identity = (key_node.tag, key_node.value)
                    if identity in seen:
                        raise ValueError(f"frontmatter has duplicate key {key_node.value!r}")
                    seen.add(identity)
                pending.append(key_node)
                pending.append(value_node)
        elif isinstance(current, yaml.SequenceNode):
            pending.extend(current.value)


def _reject_non_finite(data: Any) -> None:
    """Refuse NaN/inf scalars and alias cycles beyond a bounded depth."""
    stack: list[tuple[Any, int]] = [(data, 0)]
    cleared: dict[int, int] = {}
    while stack:
        value, depth = stack.pop()
        if value is None or isinstance(value, (bool, str, int)):
            continue
        if isinstance(value, float):
            if not math.isfinite(value):
                raise ValueError(f"frontmatter contains non-finite number {value!r}")
            continue
        if depth > _MAX_NESTING_DEPTH:
            raise ValueError("frontmatter nesting exceeds 32 levels (possible alias cycle)")
        if cleared.get(id(value), -1) >= depth:
            continue
        cleared[id(value)] = depth
        if isinstance(value, dict):
            stack.extend((part, depth + 1) for pair in value.items() for part in pair)
        elif isinstance(value, (list, tuple)):
            stack.extend((part, depth + 1) for part in value)


_BOOL_FLAGS: Final = ("draft", "listing")
_CANONICAL_BOOL_SPELLINGS: Final = ("true", "false")
_QUOTED_STYLES: Final = ("'", '"')
_BOOL_TAG: Final = "tag:yaml.org,2002:bool"
_STR_TAG: Final = "tag:yaml.org,2002:str"
_MERGE_TAG: Final = "tag:yaml.org,2002:merge"
_NON_SPECIFIC_TAG: Final = "!"


class _NonSpecificTagLoader(yaml.SafeLoader):
    """Compose ``! true`` as the string the YAML specification says it is.

    PyYAML resolves a plain scalar tagged ``!`` as if it were untagged, so
    the composed node cannot show the tag; only the parse event can. Just the
    bool resolution is corrected, so ``! <<`` stays visible as a merge key.
    """

    def compose_scalar_node(self, anchor: Any) -> yaml.ScalarNode:
        """Return the scalar node, tagged ``str`` for a ``!``-tagged bool."""
        events: Any = self  # PyYAML's stubs leave peek_event untyped
        event_tag = events.peek_event().tag
        node = super().compose_scalar_node(anchor)
        if event_tag == _NON_SPECIFIC_TAG and node.tag == _BOOL_TAG:
            node.tag = _STR_TAG
        return node


def _reject_noncanonical_value(flag: str, value_node: yaml.Node) -> None:
    """Raise ``ValueError`` unless ``value_node`` is a plain ``true``/``false``."""
    if not isinstance(value_node, yaml.ScalarNode):
        raise ValueError(f"{flag}: boolean must be unquoted true/false, got a list/mapping value")
    spelling = value_node.value
    if value_node.style in _QUOTED_STYLES:
        raise ValueError(
            f"{flag}: quoted boolean {spelling!r} is not accepted; " "use unquoted true/false"
        )
    if value_node.style is not None:
        raise ValueError(f"{flag}: block scalar is not accepted; use unquoted true/false")
    if spelling not in _CANONICAL_BOOL_SPELLINGS:
        raise ValueError(f"{flag}: boolean {spelling!r} is not accepted; use unquoted true/false")
    if value_node.tag != _BOOL_TAG:
        raise ValueError(f"{flag}: non-bool tag is not accepted; use unquoted true/false")


def _reject_noncanonical_bool_spellings(block_text: str) -> None:
    """Reject every ``draft``/``listing`` value not spelled ``true``/``false``.

    Raises:
        ValueError: a flag is quoted, a block scalar, explicitly tagged
            as a non-bool (``!!str`` or the non-specific ``!``),
            non-canonical, null, or a list/mapping; or the mapping uses a
            ``<<`` merge key. An explicit ``!!bool`` tag is accepted.
    """
    try:
        node = yaml.compose(block_text, Loader=_NonSpecificTagLoader)
    except RecursionError as exc:
        raise ValueError(
            "frontmatter draft/listing boolean check failed: nesting too deep"
        ) from exc
    except yaml.YAMLError:
        return
    if not isinstance(node, yaml.MappingNode):
        return
    for key_node, value_node in node.value:
        if key_node.tag == _MERGE_TAG:
            raise ValueError(
                "frontmatter '<<' merge key is not accepted; write draft/listing directly"
            )
        if not isinstance(key_node, yaml.ScalarNode) or key_node.value not in _BOOL_FLAGS:
            continue
        _reject_noncanonical_value(key_node.value, value_node)


def parse_frontmatter_flags(text: str) -> dict[str, Any]:
    """Parse the top YAML frontmatter mapping with strict bool flags (#6310).

    Rejected spellings: quoted 'true'/'false' (any case, incl.
    'True'/'False'), unquoted True/False/TRUE/mixed case, yes/no/on/off,
    1/0, '' (empty, quoted or bare), null/~, 'maybe' and other bare
    words, .nan/.inf, any list/mapping value, block scalars (``|``/``>``),
    explicit non-bool tags such as ``!!str`` or the non-specific ``!``
    (a string per the YAML specification), and ``<<`` merge keys. An
    explicit ``!!bool true``/``!!bool false`` is a real bool and is accepted.
    Every occurrence of a ``draft``/``listing`` key is checked, including
    duplicates.

    Raises:
        TypeError: ``text`` is not a ``str`` (bool included).
        ValueError: missing/invalid frontmatter, frontmatter is not a
            mapping, or a ``draft``/``listing`` spelling above.
    """
    if not isinstance(text, str):
        raise TypeError(f"text must be a str, got {type(text).__name__}")
    content = _frontmatter_content(text)
    _reject_noncanonical_bool_spellings(content)
    try:
        data = yaml.safe_load(content)
    except RecursionError as exc:
        raise ValueError(
            "frontmatter draft/listing boolean check failed: nesting too deep"
        ) from exc
    except yaml.YAMLError as exc:
        raise ValueError(f"frontmatter is not valid YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("frontmatter must be a YAML mapping")
    _reject_duplicate_keys(content)
    _reject_non_finite(data)
    return dict(data)


def validate_unpublished_frontmatter(text: str) -> dict[str, Any]:
    """Verify ``draft: true``, ``listing: false``, ``status: do-not-publish``.

    Only real YAML booleans pass (``draft: 1``, ``draft: 'true'``, ``draft: ! true`` fail).
    The block must open at position 0 (one leading BOM allowed), and
    ``...`` closes it like ``---``. Duplicate keys and non-finite numbers are refused.

    Raises:
        TypeError: ``text`` is not a ``str`` (bool and bytes included).
        ValueError: The block is absent, unterminated, not a mapping,
            not valid YAML, has a duplicate key or a non-finite number,
            or a required key carries the wrong value.
    """
    data = parse_frontmatter_flags(text)
    for key, wanted in (("draft", True), ("listing", False)):
        if data.get(key) is not wanted:
            raise ValueError(
                f"frontmatter {key!r} must be {str(wanted).lower()!r}, got {data.get(key)!r}"
            )
    if data.get("status") != "do-not-publish":
        raise ValueError(
            f"frontmatter 'status' must be 'do-not-publish', got {data.get('status')!r}"
        )
    return dict(data)


def check_unpublished_render_contract(
    *, repo_root: Path, sample_markdown: str | None = None
) -> UnpublishedRenderReport:
    """Verify render/sitemap exclusion, bibliography, and draft frontmatter.

    Verdicts are recomputed from ``_quarto.yml`` and the sitemap script at
    call time via the shared oracle; no recorded answer is trusted.
    """
    if not isinstance(repo_root, Path):
        raise TypeError(f"repo_root must be a Path, got {type(repo_root).__name__}")
    if sample_markdown is not None and not isinstance(sample_markdown, str):
        raise TypeError(
            f"sample_markdown must be a str or None, got {type(sample_markdown).__name__}"
        )
    patterns = extract_quarto_render_patterns(repo_root / "_quarto.yml")
    drafts = (DEFAULT_V0_DRAFT_REL, DEFAULT_V1_DRAFT_REL)
    site_render_excluded = not any(render_includes(patterns, rel.as_posix()) for rel in drafts)
    dirs = extract_sitemap_content_dirs(
        repo_root / "scripts" / "generate_sitemap.py", root=repo_root
    )
    sitemap_excluded = not any(_sitemap_dir_exposes_draft(d) for d in dirs)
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
