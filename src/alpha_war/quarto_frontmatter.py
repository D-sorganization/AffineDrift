"""Quarto frontmatter parsing with typed YAML errors (#6269).

Split out of the unpublished-render guard (#5370) so parse failures in any
metadata block raise ``QuartoFrontmatterError`` instead of being silently
skipped. Only successfully parsed mapping blocks merge, last-wins.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterator
from typing import Any, Final

import yaml

from src.alpha_war.quarto_bool_spellings import reject_noncanonical_bool_spellings

_FRONTMATTER_RE: Final[re.Pattern[str]] = re.compile(
    r"\A---\r?\n((?:.*?\r?\n)??)(?:---|\.\.\.)[ \t]*(?:\r?\n|\Z)", re.DOTALL
)
_CODE_FENCE_RE: Final[re.Pattern[str]] = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_BLOCK_END_RE: Final[re.Pattern[str]] = re.compile(
    r"^ {0,3}(?:#{1,6}(?:[ \t]|$)|(?:[-*+]|\d{1,9}[.)])(?:[ \t]|$)|(?:-{3,}|\*{3,}|_{3,})[ \t]*$)"
)
_COMMENT_OPEN_RE: Final[re.Pattern[str]] = re.compile(r"^ {0,3}<!--")
_RAW_OPEN_RE: Final[re.Pattern[str]] = re.compile(
    r"^ {0,3}<(pre|script|style|textarea)(?=[\s>]|$)", re.IGNORECASE
)
_RAW_TAGS: Final[frozenset[str]] = frozenset({"pre", "script", "style", "textarea"})
_HTML_BLOCK_TAGS: Final[frozenset[str]] = frozenset(
    {
        "address",
        "article",
        "aside",
        "base",
        "basefont",
        "blockquote",
        "body",
        "caption",
        "center",
        "col",
        "colgroup",
        "dd",
        "details",
        "dialog",
        "dir",
        "div",
        "dl",
        "dt",
        "fieldset",
        "figcaption",
        "figure",
        "footer",
        "form",
        "frame",
        "frameset",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "head",
        "header",
        "hr",
        "html",
        "iframe",
        "legend",
        "li",
        "link",
        "main",
        "menu",
        "menuitem",
        "nav",
        "noframes",
        "ol",
        "optgroup",
        "option",
        "p",
        "param",
        "search",
        "section",
        "summary",
        "table",
        "tbody",
        "td",
        "tfoot",
        "th",
        "thead",
        "title",
        "tr",
        "track",
        "ul",
    }
)
_TAG_OPEN_RE: Final[re.Pattern[str]] = re.compile(r"^ {0,3}<(/?)([A-Za-z][A-Za-z0-9-]*)")
_STANDALONE_TAG_RE: Final[re.Pattern[str]] = re.compile(
    r"^ {0,3}</?[A-Za-z][A-Za-z0-9-]*(?:\s[^<>]*?)?/?>[ \t]*$"
)
_SPECIAL_BLOCK_CLOSERS: Final[tuple[tuple[str, str], ...]] = (
    ("<?", "?>"),
    ("<!--", "-->"),
    ("<![CDATA[", "]]>"),
)
# Any ``---`` line, bare or nested in a blockquote, list item or footnote.
_PUBLISH_KEY_RE: Final[re.Pattern[str]] = re.compile(r"(?<![\w-])(draft|listing|status)(?![\w-])")
_YAML_ESCAPE_RE: Final[re.Pattern[str]] = re.compile(
    r"\\(?:x([0-9a-fA-F]{2})|u([0-9a-fA-F]{4})|U(00[0-9a-fA-F]{6})|(?:\r\n|\r|\n)[ \t>]*)"
)
_BODY_DASH_OPENER_RE: Final[re.Pattern[str]] = re.compile(r"---[ \t]*(?:\r\n|\r|\n|\Z)")
_SAFE_UNPUBLISHED_LINE_RE: Final[re.Pattern[str]] = re.compile(
    r"^(?:draft[ \t]*:[ \t]+true"
    r"|listing[ \t]*:[ \t]+false"
    r"|status[ \t]*:[ \t]+do-not-publish)[ \t]*\r?$"
)
_SAFE_NEXT_LINE_RE: Final[re.Pattern[str]] = re.compile(
    r"^(?:(?:---|\.\.\.)[ \t]*\r?$|[A-Za-z0-9_-]+[ \t]*:(?:[ \t\r]|$))"
)
_YAML_BLANK_LINE_RE: Final[re.Pattern[str]] = re.compile(r"^[ \t]*\r?$")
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
    """Load one block with ``safe_load``; any parser failure becomes typed.

    PyYAML tag constructors leak builtin errors (``ValueError``, ``KeyError``
    and others) on bad scalars, so every ``Exception`` is converted.
    """
    try:
        return yaml.safe_load(content)
    except Exception as exc:
        reason = str(exc) if isinstance(exc, yaml.YAMLError) else f"{type(exc).__name__}: {exc}"
        raise _error(
            f"frontmatter is not valid YAML (block {block_index}): {reason}",
            block_index=block_index,
            line_offset=line_offset,
            parser_message=reason,
        ) from exc


def _check_finite(
    value: Any,
    *,
    block_index: int,
    line_offset: int,
    depth: int = 0,
    cleared: dict[int, int] | None = None,
) -> None:
    """Reject NaN/inf floats and alias cycles (bounded depth) in parsed data.

    ``cleared`` maps a container id to the deepest level it has passed at, so
    aliased containers are not re-walked once per reference.
    """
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
    cleared = {} if cleared is None else cleared
    if cleared.get(id(value), -1) >= depth:
        return
    children: list[Any] = []
    if isinstance(value, dict):
        children = [part for pair in value.items() for part in pair]
    elif isinstance(value, (list, tuple)):
        children = list(value)
    for child in children:
        _check_finite(
            child,
            block_index=block_index,
            line_offset=line_offset,
            depth=depth + 1,
            cleared=cleared,
        )
    cleared[id(value)] = depth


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


def _opens_block(lines: list[str], position: int) -> bool:
    """True if the ``---`` at ``position`` opens metadata rather than a rule.

    Non-blank content on the next line opens the block directly. A blank-run
    only opens a block when it ends on a closing fence; otherwise the ``---``
    is a horizontal rule over its following paragraph.
    """
    following = lines[position + 1] if position + 1 < len(lines) else ""
    if following.strip():
        return True
    probe = position + 1
    while probe < len(lines) and not lines[probe].strip():
        probe += 1
    return probe < len(lines) and lines[probe].rstrip() in ("---", "...")


def _comment_end(lines: list[str], position: int) -> int | None:
    """Return the line closing the HTML comment opened at ``position``, if any."""
    if "-->" in lines[position].partition("<!--")[2]:
        return position
    for end in range(position + 1, len(lines)):
        if "-->" in lines[end]:
            return end
    return None


def _closing_fence(lines: list[str], position: int) -> int:
    """Return the line closing the block opened at ``position``, else ``len(lines)``."""
    for end in range(position + 1, len(lines)):
        if lines[end].rstrip() in ("---", "..."):
            return end
    return len(lines)


def _closes_code_fence(fence: re.Match[str] | None, code_fence: str) -> bool:
    """True when ``fence`` closes the open ``code_fence`` (no info text)."""
    return bool(fence and fence.group(1).startswith(code_fence) and not fence.group(2).strip())


def _is_unclosed_after_blank(lines: list[str], position: int, end: int) -> bool:
    """True when an unclosed ``---`` follows a blank line (a horizontal rule)."""
    return end == len(lines) and position > 0 and not lines[position - 1].strip()


def _comment_span_end(lines: list[str], position: int, *, boundary: bool) -> int | None:
    """Return the closing line of a comment opening at ``position``, if at a boundary."""
    if not boundary or not _COMMENT_OPEN_RE.match(lines[position]):
        return None
    return _comment_end(lines, position)


def _later_block_span(
    lines: list[str], position: int, *, index: int, first_line: int
) -> tuple[str, int] | None:
    """Return ``(content, end)`` for the block at ``position``.

    ``None`` means an unclosed ``---`` after a blank line (a horizontal
    rule); an unclosed block directly after content raises instead.
    """
    end = _closing_fence(lines, position)
    if _is_unclosed_after_blank(lines, position, end):
        return None
    if end == len(lines):
        detail = f"frontmatter block {index} is missing its closing fence"
        raise _error(
            detail,
            block_index=index,
            line_offset=first_line + position,
            parser_message=detail,
        )
    return "\n".join(lines[position + 1 : end]), end


def _is_inline_code_fence(fence: re.Match[str]) -> bool:
    """True for a backtick line whose info text holds a backtick (inline code)."""
    return fence.group(1)[0] == "`" and "`" in fence.group(2)


def _tilde_fence_opens_block(lines: list[str], position: int) -> bool:
    """True when a ``~~~`` fence at ``position`` starts a block, per Pandoc.

    Pandoc lets a backtick fence interrupt a paragraph but keeps a ``~~~``
    line that follows prose inside that paragraph, where it neither hides nor
    separates a later metadata block. A blank line, a heading, a list item or
    a thematic break before the fence does start a block.
    """
    if position == 0:
        return True
    previous = lines[position - 1]
    if not previous.strip():
        return True
    return bool(_BLOCK_END_RE.match(previous))


def _has_multiword_info(fence: re.Match[str]) -> bool:
    """True for a fence whose info string is more than one bare word.

    Pandoc does not read ```` ``` foo bar ```` (or the ``~~~`` form) as a
    fence; only a single language word or a ``{...}`` attribute block is.
    """
    info = fence.group(2).strip()
    return bool(info) and not info.startswith("{") and len(info.split()) > 1


def _classify_fence(fence: re.Match[str], lines: list[str], position: int) -> str:
    """Classify a fence-looking line: ``"inline"``, ``"text"`` or ``"open"``."""
    if _is_inline_code_fence(fence):
        return "inline"
    if _has_multiword_info(fence):
        return "text"
    if fence.group(1)[0] == "~" and not _tilde_fence_opens_block(lines, position):
        return "text"
    return "open"


def _blank_block_end(lines: list[str], position: int) -> int:
    """Return the last line of the blank-terminated HTML block at ``position``."""
    end = position
    while end + 1 < len(lines) and lines[end + 1].strip():
        end += 1
    return end


def _special_block_end(lines: list[str], position: int, content: str) -> int | None:
    """Return the closer line for a ``<?``/comment/CDATA/``<!x`` block, if any."""
    for opener, closer in _SPECIAL_BLOCK_CLOSERS:
        if not content.startswith(opener):
            continue
        for end in range(position, len(lines)):
            if closer in lines[end]:
                return end
        return len(lines) - 1
    if content.startswith("<!") and len(content) > 2 and content[2].isalpha():
        for end in range(position, len(lines)):
            if ">" in lines[end]:
                return end
        return len(lines) - 1
    return None


def _html_block_end(lines: list[str], position: int) -> int | None:
    """Return the last raw-HTML line of the block at ``position``, if it opens one.

    CommonMark/Pandoc HTML blocks (types 2-7) are literal text: a fence-looking
    line inside one opens no code fence, so a metadata block after the HTML
    block (after its blank line, or after its closer) is real metadata.
    """
    line = lines[position]
    content = line.lstrip(" ")
    if len(line) - len(content) > 3 or not content.startswith("<"):
        return None
    special = _special_block_end(lines, position, content)
    if special is not None:
        return special
    tag = _TAG_OPEN_RE.match(line)
    if tag is None or tag.group(2).lower() in _RAW_TAGS:
        return None
    if tag.group(2).lower() in _HTML_BLOCK_TAGS:
        return _blank_block_end(lines, position)
    at_boundary = position == 0 or not lines[position - 1].strip()
    if at_boundary and _STANDALONE_TAG_RE.match(line):
        return _blank_block_end(lines, position)
    return None


def _mark_html_blocks(lines: list[str], raw: set[int]) -> None:
    """Mark every line inside an HTML block, where no code fence opens."""
    for position in range(len(lines)):
        if position in raw:
            continue
        end = _html_block_end(lines, position)
        if end is not None:
            raw.update(range(position, end + 1))


def _fence_lines(lines: list[str]) -> set[int]:
    """Return the positions inside raw HTML blocks, where no code fence opens.

    Fence-looking lines inside ``<pre>`` and friends are literal text to Pandoc.
    """
    raw: set[int] = set()
    for position, line in enumerate(lines):
        opener = _RAW_OPEN_RE.match(line)
        if opener is None or position in raw:
            continue
        closer = f"</{opener.group(1).lower()}>"
        for end in range(position, len(lines)):
            if closer in lines[end].lower():
                raw.update(range(position, end + 1))
                break
    _mark_html_blocks(lines, raw)
    return raw


def _later_blocks(text: str, start: int) -> Iterator[tuple[str, int]]:
    """Yield ``(content, line_offset)`` for each metadata block after the first.

    Follows Pandoc's rule: an opening ``---`` follows a blank line (or the
    previous block) and carries content or a closing fence. Any other ``---``
    is body text (horizontal rule, heading underline), as is everything in a
    code fence or an HTML comment. An unclosed ``---`` after a blank line is a
    horizontal rule.

    Raises:
        QuartoFrontmatterError: If a block appended directly to the previous
            one has no closing fence, or a code fence is never closed.
    """
    lines = [line.rstrip("\r\n") for line in text[start:].split("\n")]
    first_line = text.count("\n", 0, start) + 1
    code_fence = ""
    fence_position = 0
    raw = _fence_lines(lines)
    boundary = True
    index = position = 0
    while position < len(lines):
        line = lines[position]
        fence = _CODE_FENCE_RE.match(line) if code_fence or position not in raw else None
        if code_fence:
            if _closes_code_fence(fence, code_fence):
                code_fence = ""
                boundary = True
                position += 1
                continue
        elif fence:
            kind = _classify_fence(fence, lines, position)
            if kind != "open":
                # Inline code or a ``~~~`` line inside a paragraph: neither
                # hides nor separates a following metadata block, so the next
                # ``---`` still opens one.
                boundary = kind == "inline"
                position += 1
                continue
            code_fence, fence_position = fence.group(1), position
        elif (closing := _comment_span_end(lines, position, boundary=boundary)) is not None:
            boundary = lines[closing].rstrip().endswith("-->")
            position = closing + 1
            continue
        elif boundary and line.rstrip() == "---" and _opens_block(lines, position):
            span = _later_block_span(lines, position, index=index + 1, first_line=first_line)
            if span is None:
                boundary = False
                position += 1
                continue
            index += 1
            content, end = span
            yield content, first_line + position
            position = end + 1
            boundary = True
            continue
        boundary = not line.strip()
        position += 1
    if code_fence:
        detail = f"code fence before frontmatter block {index + 1} is never closed"
        raise _error(
            detail,
            block_index=index + 1,
            line_offset=first_line + fence_position,
            parser_message=detail,
        )


def _check_bool_spellings(block_text: str, *, block_index: int, line_offset: int) -> None:
    """Apply the strict ``draft``/``listing`` spelling rule with a typed error."""
    try:
        reject_noncanonical_bool_spellings(block_text)
    except ValueError as exc:
        raise _error(
            str(exc), block_index=block_index, line_offset=line_offset, parser_message=str(exc)
        ) from exc


def _reject_duplicate_keys(block_text: str, *, block_index: int, line_offset: int) -> None:
    """Reject a key written twice inside one block.

    A duplicate key is a forged-record shape: readers see the first value
    while ``safe_load`` keeps the last. Duplicates across separate blocks
    stay last-wins (see ``_merge_later_blocks``).
    """
    try:
        node = yaml.compose(block_text)
    except (yaml.YAMLError, RecursionError) as exc:
        raise _error(
            f"frontmatter is not valid YAML (block {block_index}): {exc}",
            block_index=block_index,
            line_offset=line_offset,
            parser_message=str(exc),
        ) from exc
    # Walk every mapping: a nested last-wins merge is the same forged-record
    # shape. ``visited`` stops alias cycles.
    pending: list[yaml.Node] = [node] if node is not None else []
    visited: set[int] = set()
    while pending:
        current = pending.pop()
        if id(current) in visited:
            continue
        visited.add(id(current))
        if isinstance(current, yaml.SequenceNode):
            pending.extend(current.value)
        elif isinstance(current, yaml.MappingNode):
            seen_keys: set[tuple[str, str]] = set()
            for key_node, value_node in current.value:
                pending.extend((key_node, value_node))
                if not isinstance(key_node, yaml.ScalarNode):
                    continue
                identity = (key_node.tag, key_node.value)
                if identity in seen_keys:
                    detail = f"frontmatter block {block_index} has duplicate key {key_node.value!r}"
                    raise _error(
                        detail,
                        block_index=block_index,
                        line_offset=line_offset,
                        parser_message=detail,
                    )
                seen_keys.add(identity)


def _parse_block(content: str, *, block_index: int, line_offset: int) -> dict[str, Any]:
    """Validate one metadata block and return its mapping."""
    _check_bool_spellings(content, block_index=block_index, line_offset=line_offset)
    data = _load_block(content, block_index=block_index, line_offset=line_offset)
    mapping = _require_mapping(data, block_index=block_index, line_offset=line_offset)
    _reject_duplicate_keys(content, block_index=block_index, line_offset=line_offset)
    return mapping


def _merge_later_blocks(text: str, merged: dict[str, Any], first_end: int) -> dict[str, Any]:
    """Validate blocks after the first and merge them into ``merged``, last-wins."""
    for index, (content, line_offset) in enumerate(_later_blocks(text, first_end), start=1):
        merged.update(_parse_block(content, block_index=index, line_offset=line_offset))
    return merged


def _decode_escape(match: re.Match[str]) -> str:
    """Decode one YAML escape; an escaped line break joins the two lines."""
    digits = match.group(1) or match.group(2) or match.group(3)
    if digits is None:
        return ""
    code = int(digits, 16)
    return chr(code) if code <= 0x10FFFF else match.group(0)


def _is_safe_unpublished_line(lines: list[str], index: int) -> bool:
    """True when ``lines[index]`` is a standalone unpublished assignment.

    A YAML plain scalar that continues onto an indented subsequent line folds
    onto the preceding value and turns it into something else entirely (for
    example ``"do-not-publish published"`` or ``"false \\xa0"``). Only genuine
    YAML blank lines (ASCII space/tab ``s-white`` plus optional ``\\r``) are
    skipped; non-ASCII Unicode whitespace is ``nb-char`` in YAML and fails
    closed as a continuation.
    """
    if _SAFE_UNPUBLISHED_LINE_RE.match(lines[index]) is None:
        return False
    for following in lines[index + 1 :]:
        if _YAML_BLANK_LINE_RE.match(following) is None:
            return _SAFE_NEXT_LINE_RE.match(following) is not None
    return True


def _reject_published_spans(text: str) -> None:
    """Refuse a publish-key mention after any body line ending in ``---``.

    Containers, fences, comments and YAML syntax are deliberately not modelled:
    deciding what Pandoc reads has repeatedly failed open. The only mention
    accepted is a raw, unescaped column-0 line spelling the unpublished value
    and followed by another column-0 key, a closing fence, or EOF. Indented
    multiline plain-scalar continuations (including Unicode whitespace
    ``nb-char`` lines) are rejected because YAML folds them into a different
    scalar value.

    Raises:
        TypeError: ``text`` is not a ``str`` (bool included).
        ValueError: the body mentions ``draft``, ``listing``, or ``status``
            after a ``---`` line outside a standalone allowlisted value.
    """
    if not isinstance(text, str):
        raise TypeError(f"text must be a str, got {type(text).__name__}")
    stripped = text.removeprefix(_BOM)
    match = _FRONTMATTER_RE.match(stripped)
    body = stripped[match.end() if match else 0 :]
    opener = _BODY_DASH_OPENER_RE.search(body)
    if opener is None:
        return
    raw_lines = body[opener.end() :].split("\n")
    unverified = "\n".join(
        "" if _is_safe_unpublished_line(raw_lines, idx) else line
        for idx, line in enumerate(raw_lines)
    )
    probe = _YAML_ESCAPE_RE.sub(_decode_escape, unverified)
    mention = _PUBLISH_KEY_RE.search(probe)
    if mention is not None:
        raise ValueError(f"body mentions {mention.group(1)!r} after a '---' line")


def parse_frontmatter_flags(text: str) -> dict[str, Any]:
    """Parse frontmatter mappings (later blocks last-wins) with strict bools (#6310).

    Rejected spellings: quoted 'true'/'false' (any case, incl.
    'True'/'False'), unquoted True/False/TRUE/mixed case, yes/no/on/off,
    1/0, '' (empty, quoted or bare), null/~, 'maybe' and other bare
    words, .nan/.inf, any list/mapping value, block scalars (``|``/``>``),
    explicit non-bool tags such as ``!!str`` or the non-specific ``!``
    (a string per the YAML specification), and ``<<`` merge keys. An
    explicit ``!!bool true``/``!!bool false`` is a real bool and is accepted.
    Every occurrence of a ``draft``/``listing`` key is checked, including
    duplicates. Because the boolean rule also binds ``listing``, a general
    Quarto listing-configuration mapping (such as the ``listing:`` block of
    ``resources/articles.qmd``) intentionally raises here; only the strict
    publish-flag spellings parse.

    Raises:
        TypeError: ``text`` is not a ``str`` (bool included).
        QuartoFrontmatterError: any metadata block is missing, malformed,
            unclosed, not a mapping, holds a non-finite number or a
            duplicate key, or uses a ``draft``/``listing`` spelling above.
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
    merged = dict(_parse_block(match.group(1), block_index=0, line_offset=1))
    return _merge_later_blocks(text, merged, match.end())


def validate_unpublished_frontmatter(text: str) -> dict[str, Any]:
    """Verify ``draft: true``, ``listing: false``, and ``status: do-not-publish``."""
    flags = parse_frontmatter_flags(text)
    _reject_published_spans(text)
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
