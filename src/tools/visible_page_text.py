"""What of a ``.qmd`` page's source reaches the rendered HTML, and what shows (#6424).

This reads the source, so it errs towards hidden: conditional or collapsed
content, code cells, other-format raw blocks, attribute values and every
shortcode argument except ``caption`` do not count. An image's text counts only
where the image is a paragraph of its own, which Pandoc shows as a caption. It
cannot see text hidden by a stylesheet rule other than the classes listed here,
by positioning it off screen or behind a tab.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping, Sequence
from html.parser import HTMLParser
from itertools import groupby
from operator import itemgetter

_HIDDEN_TAGS = frozenset(
    {"audio", "canvas", "datalist", "desc", "head", "iframe", "noscript", "object", "script"}
    | {"style", "template", "title", "video"}
)
_VOID_TAGS = frozenset(
    {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track"}
    | {"wbr"}
)
#: Elements a browser sets apart, so the words on either side do not join.
_BLOCK_TAGS = frozenset(
    "address article aside blockquote br caption dd details dialog div dl dt fieldset figcaption "
    "figure footer h1 h2 h3 h4 h5 h6 header hr li main nav ol p pre section summary table tbody "
    "td th thead tr ul".split()
)
_HIDDEN_CLASSES = frozenset(
    {"collapse", "content-hidden", "content-visible", "d-none", "hidden", "invisible", "sr-only"}
    | {"visually-hidden"}
)
_CSS_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
#: Zero in any CSS spelling (0, 0.0, .00, 0e3), or a negative value, which clamps to it.
_ZERO = r"(?:\+?(?:0+(?:\.0*)?|\.0+)(?:e[+-]?\d+)?(?![.\d])|-\.?\d)"
#: ``transparent``, or a colour whose alpha is zero.
_CLEAR = (
    rf"(?:transparent|#(?:[0-9a-f]{{3}}0|[0-9a-f]{{6}}00)(?![0-9a-f])"
    rf"|(?:rgb|hsl)a?\((?:(?:[^,()/]*,){{3}}|[^()/]*/)\s*{_ZERO}%?\s*\))"
)
_HIDING_STYLE = re.compile(
    rf"display\s*:\s*none|visibility\s*:\s*(?:hidden|collapse)"
    rf"|(?:opacity|font-size)\s*:\s*{_ZERO}"
    rf"|(?<![\w-])(?:-webkit-text-fill-)?color\s*:\s*{_CLEAR}",
    re.IGNORECASE,
)

#: Comments and processing instructions, which a browser never displays.
_COMMENT = re.compile(r"<!--.*?-->|<\?[^<>]*>", re.DOTALL)
#: A code fence. Pandoc reads one indented four or more spaces as text.
_OPENER = re.compile(r"^ {0,3}(?P<ticks>`{3,}(?=[^`]*$)|~{3,})(?P<info>.*)$")
#: Comments and elements whose content is not Markdown, so a fence inside is text.
_VERBATIM = re.compile(r"<!--|<(pre|script|style|textarea)\b", re.IGNORECASE)
_FENCE_LINE = re.compile(r"^\s*(?P<ticks>`{3,}(?=[^`]*$)|~{3,})(?P<info>.*)$")
_DIV_LINE = re.compile(r"^\s*:{3,}(?P<info>.*)$")
_HEADING_LINE = re.compile(
    r"^(?P<marks>#{1,6})[ \t].*?(?:\{(?P<attrs>(?:[^{}\"']|\"[^\"]*\"|'[^']*')*)\})?[ \t]*$"
)
_INLINE_CODE = re.compile(
    r"(?P<ticks>`+)(?!`)(?P<code>(?:(?!\n[ \t]*\n).)+?)(?<!`)(?P=ticks)(?!`)"
    r"(?:\{(?:=(?P<format>[\w-]+)|(?P<attrs>(?:[^{}\"'\n]|\"[^\"\n]*\"|'[^'\n]*')*))\})?",
    re.DOTALL,
)
#: Mid-page YAML metadata: "---" after a blank line, up to "---" or "...".
_METADATA = re.compile(
    r"(?:\A|(?<=\n\n))---[ \t]*\n(?![ \t]*\n).*?\n(?:---|\.\.\.)[ \t]*(?=\n|\Z)", re.DOTALL
)
#: A reference or footnote definition, with its continuation lines.
_DEFINITION = re.compile(
    r"^ {0,3}\[[^\]\n]+\]:.*(?:\n(?![ \t]*(?:$|<)).*)*"
    r"(?:\n(?:[ \t]*\n)+(?: {4}|\t).*(?:\n(?![ \t]*(?:$|<)).*)*)*",
    re.MULTILINE,
)
#: Raw TeX, which Pandoc leaves out of HTML.
_TEX_ENVIRONMENT = re.compile(r"\\begin\{([A-Za-z]+\*?)\}.*?\\end\{\1\}", re.DOTALL)
_TEX_COMMAND = re.compile(
    r"\\[A-Za-z]+\*?(?:[ \t]*(?:\[[^\]\n]*\]|\{(?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*\}))+"
)
_LINK_TARGET = re.compile(r"(?<=\])\((?:[^()\"]|\"[^\"]*\"|\([^()\"]*\))*\)")
#: Any braces after "]" and, elsewhere, braces that open like an attribute list.
_ATTRIBUTE_BLOCK = re.compile(
    r"(?:(?<=\])\{(?!\{)|(?<!\{)\{(?=\s*(?:[#.][A-Za-z_]|[\w:-]+\s*=|-\s*\})))"
    r"(?P<attrs>(?:[^{}\"']|\"[^\"]*\"|'[^']*')*)\}"
)
_IMAGE = re.compile(r"!\[(?:[^\[\]]|\[(?:[^\[\]]|\[[^\[\]]*\])*\])*\](?:\[[^\[\]]*\])?")
_PARAGRAPH_BREAK = re.compile(r"\n[ \t]*\n")
#: The hidden half of ``[text][label]``, footnote marks, and citation or list keys.
_REFERENCE_LABEL = re.compile(r"(?<=\])\[(?:[^\[\]]|\[[^\[\]]*\])*\]|\[\^[^\]\n]*\]")
_KEY = re.compile(r"\(@[\w-]*\)|(?<![\w@])@\w(?:[\w:.-]*\w)?")
_ATTRIBUTE = re.compile(r"([\w:-]+)\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s}]+)|(?<![\w#-])([A-Za-z][\w-]*)")
_SHORTCODE = re.compile(r"\{\{<(?:\"[^\"]*\"|'[^']*'|[^\"'>]|>(?!\}\}))*>\}\}")
_CAPTION = re.compile(r"(?<![\w-])caption\s*=\s*(?:\"([^\"]*)\"|'([^']*)')")
# A "<" that does not open a tag, such as one in $a<b$, is text.
_STRAY_LESS_THAN = re.compile(r"<(?!/?[A-Za-z][\w:-]*(?=[\s/>])(?:[^<>\"']|\"[^\"]*\"|'[^']*')*>)")


def _hides(tag: str, attrs: Mapping[str, str | None]) -> bool:
    """Return True when an element's content is not displayed."""
    return (
        tag in _HIDDEN_TAGS
        or "hidden" in attrs
        or (tag == "dialog" and "open" not in attrs)
        or (attrs.get("collapse") or "").lower() == "true"
        or bool(_HIDING_STYLE.search(_CSS_COMMENT.sub("", attrs.get("style") or "")))
        or not _HIDDEN_CLASSES.isdisjoint((attrs.get("class") or "").split())
    )


def _attributes_hide(block: str) -> bool:
    """Return True when a Pandoc attribute list (or bare div class) hides content."""
    classes: list[str] = []
    attrs: dict[str, str] = {}
    for key, value, name in _ATTRIBUTE.findall(block):
        if name:
            classes.append(name)
        elif key.lower() == "class":
            classes += value.strip("\"'").split()
        else:
            attrs[key.lower()] = value.strip("\"'")
    return _hides("div", {**attrs, "class": " ".join(classes)})


class _DisplayedText(HTMLParser):
    """Collect the character data that no enclosing element hides."""

    def __init__(self) -> None:
        """Start with no open element and no text."""
        super().__init__(convert_charrefs=True)
        #: (tag, hides its content, is a closed <details>)
        self._open: list[tuple[str, bool, bool]] = []
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Open an element that can hold content, noting whether it hides it."""
        self._separate(tag)
        if tag not in _VOID_TAGS:
            values = dict(attrs)
            collapsed = tag == "details" and "open" not in values
            self._open.append((tag, _hides(tag, values), collapsed))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Open the element: browsers ignore the slash on a non-void HTML element."""
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        """Close the nearest matching element and anything left open inside it."""
        self._separate(tag)
        for index in range(len(self._open) - 1, -1, -1):
            if self._open[index][0] == tag:
                del self._open[index:]
                return

    def _separate(self, tag: str) -> None:
        """Put a space where a block element starts or ends."""
        if tag in _BLOCK_TAGS:
            self.parts.append(" ")

    def handle_data(self, data: str) -> None:
        """Keep the data if a reader can see it."""
        children = [tag for tag, _, _ in self._open[1:]] + [""]
        if not any(
            # A closed <details> still shows its <summary>.
            hidden or (collapsed and child != "summary")
            for (_, hidden, collapsed), child in zip(self._open, children, strict=False)
        ):
            self.parts.append(data)


def _block_end(lines: Sequence[str], start: int) -> tuple[int, bool]:
    """Return where the block opening at ``start`` ends, and whether it is literal code.

    A block with no closer is ordinary text, so only its first line is consumed.
    Code counts as literal only after a blank line, because Pandoc does not open
    every fence inside a paragraph, and a fence with no language must also be
    followed by one, so that a closing fence is not taken for an opening one.
    """
    fence = _OPENER.match(lines[start])
    literal = False
    if fence:
        ticks, info = fence["ticks"], fence["info"].strip()
        closer = re.compile(rf"^ {{0,3}}{ticks[0]}{{{len(ticks)},}}\s*$")
        literal = not (info.startswith("{") or lines[start].startswith(" "))
        literal = literal and not (start and lines[start - 1].strip())
    else:
        opener = _VERBATIM.search(_INLINE_CODE.sub("", lines[start]))
        if opener is None:
            return start + 1, False
        closer = re.compile(rf"</{opener[1]}" if opener[1] else "-->", re.IGNORECASE)
        if closer.search(lines[start], max(lines[start].find(opener[0]), 0)):
            return start + 1, False
    for index in range(start + 1, len(lines)):
        if closer.search(lines[index]):
            if literal and not info:
                literal = not "".join(lines[index + 1 : index + 2]).strip()
            return index + 1, literal
    return start + 1, False


def without_literal_code(content: str) -> str:
    """Drop fenced code that only shows its source; keep raw and executable blocks.

    Anything uncertain is kept, so that a file it mentions still needs a record.
    """
    lines = content.split("\n")
    kept: list[str] = []
    index = 0
    while index < len(lines):
        end, literal = _block_end(lines, index)
        kept += [""] if literal else lines[index:end]
        index = end
    return "\n".join(kept)


def _unfenced_lines(content: str) -> Iterator[tuple[bool, str]]:
    """Yield ``(is_markdown, line)``; of fenced blocks only raw ``{=html}`` is kept.

    Each fence becomes a blank line, because it ends a Markdown paragraph. A raw
    block counts only once it closes, and nothing after an unclosed fence does.
    """
    fence = ""
    deepest_closer = 0
    raw: list[str] | None = None
    for line in content.splitlines():
        marker = _FENCE_LINE.match(line)
        if not fence:
            if marker:
                fence = marker["ticks"]
                deepest_closer = len(line) - len(line.lstrip()) + 3
                raw = [] if marker["info"].replace(" ", "") == "{=html}" else None
            yield True, "" if marker else line
        elif (
            marker
            and marker["ticks"].startswith(fence)
            and not marker["info"].strip()
            and len(line) - len(line.lstrip()) <= deepest_closer
        ):
            yield from ((False, raw_line) for raw_line in raw or [])
            fence = ""
            yield True, ""
        elif raw is not None:
            raw.append(line)


def _displayed_lines(content: str) -> Iterator[tuple[bool, str]]:
    """Drop hidden fenced divs and hidden heading sections, with their contents."""
    divs: list[bool] = []
    hidden_level = 0  # of the heading whose section is hidden, or 0
    for is_markdown, line in _unfenced_lines(content):
        div = _DIV_LINE.match(line) if is_markdown else None
        heading = _HEADING_LINE.match(line) if is_markdown else None
        if div:
            info = div["info"].strip().rstrip(":").strip()
            if info:
                divs.append(_attributes_hide(info))
            elif divs:
                divs.pop()
            line = ""
        elif heading and len(heading["marks"]) <= (hidden_level or 6):
            hides = _attributes_hide(heading["attrs"] or "")
            hidden_level = len(heading["marks"]) if hides else 0
        if not hidden_level and not any(divs):
            yield is_markdown, line


def _span_start(text: str, end: int) -> int:
    """Return where the bracketed span closing just before ``end`` begins."""
    depth = 0
    for index in range(end - 1, -1, -1):
        depth += {"]": 1, "[": -1}.get(text[index], 0)
        if depth == 0:
            return index
    return end


def _inline_code(match: re.Match[str]) -> str:
    """Show code as literal text; unwrap raw HTML and drop hidden or other-format code."""
    if match["format"] is not None:
        return match["code"] if match["format"].startswith("html") else ""
    if _attributes_hide(match["attrs"] or ""):
        return ""
    return match[0].replace("<", "&lt;")


def _drop_alt_text(text: str) -> str:
    """Remove each image that is not a whole paragraph: its text is only ``alt``."""
    parts = []
    for part in _PARAGRAPH_BREAK.split(text):
        # A captioned figure keeps its own text, but not that of an image inside it.
        kept = 2 if _IMAGE.fullmatch(part.strip()) else 0
        part = part.strip() if kept else part
        parts.append(part[:kept] + _IMAGE.sub("", part[kept:]))
    return "\n\n".join(parts)


def _displayed_markdown(text: str) -> str:
    """Drop Markdown that the HTML page does not display as text."""
    text = _INLINE_CODE.sub(_inline_code, _METADATA.sub("", text))
    text = _TEX_COMMAND.sub("", _TEX_ENVIRONMENT.sub("", text))
    text = _LINK_TARGET.sub("", _DEFINITION.sub("", text))
    text = _KEY.sub("", text)
    position = 0
    while match := _ATTRIBUTE_BLOCK.search(text, position):
        position = match.start()
        if _attributes_hide(match["attrs"]):
            if text.endswith("]", 0, position):
                position = _span_start(text, position)
            else:  # for example a setext heading: drop the line marked as hidden
                position = text.rfind("\n", 0, position) + 1
        text = text[:position] + text[match.end() :]
    return _REFERENCE_LABEL.sub("", _drop_alt_text(text))


def _shortcode_caption(match: re.Match[str]) -> str:
    """Return the only shortcode argument that is displayed."""
    return " ".join(double or single for double, single in _CAPTION.findall(match[0]))


def visible_text(content: str) -> str:
    """Return the displayed text of a page body, with whitespace collapsed."""
    # An empty tag, not nothing: a comment beside an image stops it being a figure.
    lines = _displayed_lines(_COMMENT.sub("<wbr>", content))
    runs: list[str] = []
    for is_markdown, group in groupby(lines, key=itemgetter(0)):
        run = "\n".join(line for _, line in group)
        if is_markdown:
            runs.append(_displayed_markdown(run))
            continue
        # A comment left open in raw HTML hides the rest of the page from a browser.
        shown, unclosed, _ = run.partition("<!--")
        runs.append(shown)
        if unclosed:
            break
    text = "\n".join(runs)
    text = _SHORTCODE.sub(_shortcode_caption, text)
    parser = _DisplayedText()
    parser.feed(_STRAY_LESS_THAN.sub("&lt;", text))
    parser.close()
    return " ".join("".join(parser.parts).split())
