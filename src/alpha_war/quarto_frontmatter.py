"""Quarto frontmatter parsing with typed YAML errors (#6269).

Split out of the unpublished-render guard (#5370) so parse failures in any
metadata block raise ``QuartoFrontmatterError`` instead of being silently
skipped. Only successfully parsed mapping blocks merge, last-wins.
"""

from __future__ import annotations

import math
import re
from typing import Any, Final

import yaml

_FRONTMATTER_RE: Final[re.Pattern[str]] = re.compile(
    r"\A---\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.DOTALL
)
_LATER_METADATA_BLOCK_RE: Final[re.Pattern[str]] = re.compile(
    r"^---[ \t]*\r?\n(.*?)^(?:---|\.\.\.)(?:[ \t]*\r?\n|\Z)",
    re.DOTALL | re.MULTILINE,
)
_LINE_RE: Final[re.Pattern[str]] = re.compile(r"^.*(?:\r?\n|\Z)", re.MULTILINE)
_BOOL_SINCE_KEYS: Final[frozenset[str]] = frozenset({"draft", "listing"})
_MAX_NESTING_DEPTH: Final[int] = 32
_BOM: Final[str] = "\ufeff"


class QuartoFrontmatterError(ValueError):
    """YAML/frontmatter parse failure with document location (#6269)."""

    def __init__(
        self, message: str, *, block_index: int, line_offset: int, parser_message: str
    ) -> None:
        """Validate and store the failing block location and parser message."""
        if not isinstance(message, str):
            raise TypeError(f"message must be a str, got {type(message).__name__}")
        if not message:
            raise ValueError("message must be non-empty")
        if type(block_index) is bool or not isinstance(block_index, int):
            raise TypeError(f"block_index must be an int, got {type(block_index).__name__}")
        if block_index < 0:
            raise ValueError(f"block_index must be >= 0, got {block_index}")
        if type(line_offset) is bool or not isinstance(line_offset, int):
            raise TypeError(f"line_offset must be an int, got {type(line_offset).__name__}")
        if line_offset < 1:
            raise ValueError(f"line_offset must be >= 1, got {line_offset}")
        if not isinstance(parser_message, str):
            raise TypeError(f"parser_message must be a str, got {type(parser_message).__name__}")
        if not parser_message:
            raise ValueError("parser_message must be non-empty")
        super().__init__(message)
        self.block_index = block_index
        self.line_offset = line_offset
        self.parser_message = parser_message


def _error(
    message: str, *, block_index: int, line_offset: int, parser_message: str
) -> QuartoFrontmatterError:
    """Build a ``QuartoFrontmatterError`` for the given block location."""
    return QuartoFrontmatterError(
        message, block_index=block_index, line_offset=line_offset, parser_message=parser_message
    )


def _load_block(content: str, *, block_index: int, line_offset: int) -> Any:
    """Load one block with ``safe_load``; any parser failure becomes typed."""
    try:
        return yaml.safe_load(content)
    except (yaml.YAMLError, RecursionError) as exc:
        raise _error(
            f"frontmatter block {block_index} is not valid YAML: {exc}",
            block_index=block_index,
            line_offset=line_offset,
            parser_message=str(exc),
        ) from exc


def _check_finite(value: Any, *, block_index: int, line_offset: int, depth: int) -> None:
    """Reject NaN/inf floats and alias cycles (bounded depth) in parsed data."""
    if type(value) is bool or value is None or isinstance(value, (str, int)):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise _error(
                f"frontmatter block {block_index} contains non-finite number {value!r}",
                block_index=block_index,
                line_offset=line_offset,
                parser_message=f"non-finite numeric value: {value!r}",
            )
        return
    if depth > _MAX_NESTING_DEPTH:
        raise _error(
            f"frontmatter block {block_index} nesting exceeds {_MAX_NESTING_DEPTH} levels",
            block_index=block_index,
            line_offset=line_offset,
            parser_message="frontmatter nesting too deep (possible alias cycle)",
        )
    if isinstance(value, dict):
        for key, item in value.items():
            _check_finite(key, block_index=block_index, line_offset=line_offset, depth=depth + 1)
            _check_finite(item, block_index=block_index, line_offset=line_offset, depth=depth + 1)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _check_finite(item, block_index=block_index, line_offset=line_offset, depth=depth + 1)


def _reject_noncanonical_bool_spellings(
    block_text: str, *, block_index: int, line_offset: int
) -> None:
    """Reject ``draft``/``listing`` values spelled outside YAML 1.2 booleans."""
    try:
        node = yaml.compose(block_text)
    except (yaml.YAMLError, RecursionError) as exc:
        raise _error(
            f"frontmatter block {block_index} is not valid YAML: {exc}",
            block_index=block_index,
            line_offset=line_offset,
            parser_message=str(exc),
        ) from exc
    if not isinstance(node, yaml.MappingNode):
        return
    for key_node, value_node in node.value:
        if not isinstance(key_node, yaml.ScalarNode) or key_node.value not in _BOOL_SINCE_KEYS:
            continue
        if not isinstance(value_node, yaml.ScalarNode):
            continue
        if value_node.style not in (None, "") and value_node.value in ("true", "false"):
            continue
        if value_node.value not in ("true", "false"):
            detail = (
                f"frontmatter {key_node.value!r} must be 'true' or 'false', "
                f"got {value_node.value!r}"
            )
            raise _error(
                detail, block_index=block_index, line_offset=line_offset, parser_message=detail
            )


def _require_mapping(data: Any, *, block_index: int, line_offset: int) -> dict[str, Any]:
    """Return ``data`` if it is a finite mapping, else raise the typed error."""
    _check_finite(data, block_index=block_index, line_offset=line_offset, depth=0)
    if not isinstance(data, dict):
        detail = (
            f"frontmatter block {block_index} must be a YAML mapping, got {type(data).__name__}"
        )
        raise _error(
            detail, block_index=block_index, line_offset=line_offset, parser_message=detail
        )
    return data


def _check_unterminated_later(text: str, start: int, spans: list[tuple[int, int]]) -> None:
    """Raise for a ``---`` fence after the first block with no closing fence."""
    later_starts = [span_start for span_start, _ in spans]
    for line in _LINE_RE.finditer(text, start):
        offset = line.start()
        if any(span_start <= offset < span_end for span_start, span_end in spans):
            continue
        if line.group(0).rstrip("\r\n").rstrip(" \t") != "---":
            continue
        block_index = 1 + sum(1 for span_start in later_starts if span_start < offset)
        line_offset = text.count("\n", 0, offset) + 1
        detail = f"frontmatter block {block_index} is missing its closing fence"
        raise _error(
            detail, block_index=block_index, line_offset=line_offset, parser_message=detail
        )


def _merge_later_blocks(text: str, merged: dict[str, Any], first_end: int) -> dict[str, Any]:
    """Validate blocks after the first and merge them into ``merged``, last-wins."""
    spans: list[tuple[int, int]] = []
    for index, block in enumerate(_LATER_METADATA_BLOCK_RE.finditer(text, first_end), start=1):
        line_offset = text.count("\n", 0, block.start()) + 1
        data = _load_block(block.group(1), block_index=index, line_offset=line_offset)
        mapping = _require_mapping(data, block_index=index, line_offset=line_offset)
        _reject_noncanonical_bool_spellings(
            block.group(1), block_index=index, line_offset=line_offset
        )
        merged.update(mapping)
        spans.append((block.start(), block.end()))
    _check_unterminated_later(text, first_end, spans)
    return merged


def parse_frontmatter_flags(text: str) -> dict[str, Any]:
    """Parse the top YAML frontmatter mapping, merging later blocks last-wins.

    Raises:
        TypeError: If ``text`` is not a ``str``.
        QuartoFrontmatterError: If any metadata block is malformed, is not a
            mapping, holds a non-finite number, or lacks a closing fence.
    """
    if not isinstance(text, str):
        raise TypeError(f"text must be a str, got {type(text).__name__}")
    if text.startswith(_BOM):
        text = text.removeprefix(_BOM)
    match = _FRONTMATTER_RE.match(text)
    if match is None:
        if text.startswith("---"):
            detail = "frontmatter block 0 is missing its closing fence"
        else:
            detail = "missing YAML frontmatter block"
        raise _error(detail, block_index=0, line_offset=1, parser_message=detail)
    data = _load_block(match.group(1), block_index=0, line_offset=1)
    merged = dict(_require_mapping(data, block_index=0, line_offset=1))
    _reject_noncanonical_bool_spellings(match.group(1), block_index=0, line_offset=1)
    return _merge_later_blocks(text, merged, match.end())


def validate_unpublished_frontmatter(text: str) -> dict[str, Any]:
    """Verify ``draft: true``, ``listing: false``, and ``status: do-not-publish``."""
    flags = parse_frontmatter_flags(text)
    for key, wanted in (("draft", True), ("listing", False)):
        if flags.get(key) is not wanted:
            raise ValueError(
                f"frontmatter {key!r} must be {str(wanted).lower()!r}, got {flags.get(key)!r}"
            )
    if flags.get("status") != "do-not-publish":
        raise ValueError(
            f"frontmatter 'status' must be 'do-not-publish', got {flags.get('status')!r}"
        )
    return flags
