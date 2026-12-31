"""What of a ``.qmd`` page reaches the rendered HTML, and what a reader surely sees (#6424).

Page source cannot show that text is visible, because CSS can hide it in too many
ways. So a disclosure counts only in a form that is visible by construction, and
everything else fails closed. Site stylesheets and scripts are outside what the
source can show; checking the rendered page is #6428.
"""

from __future__ import annotations

import html
import re
from collections.abc import Sequence
from html.parser import HTMLParser

from src.tools.site_page_scan import page_body

#: Told to the author whose disclosure does not count.
ACCEPTED_FORMS = (
    "a plain top-level paragraph, a vis-video caption, or the explainer figcaption, "
    "with no other HTML, attributes, styles or containers around it, on a page with no <style>, "
    "and after nothing whose output cannot be read, such as a code cell or an unknown block"
)

_VOID_TAGS = frozenset(
    {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track"}
    | {"wbr"}
)
#: A code fence. Pandoc reads one indented four or more spaces as text.
_OPENER = re.compile(r"^ {0,3}(?P<ticks>`{3,}(?=[^`]*$)|~{3,})(?P<info>.*)$")
#: Comments and elements whose content is not Markdown, so a fence inside is text.
_VERBATIM = re.compile(r"<!--|<(pre|script|style|textarea)\b", re.IGNORECASE)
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
#: A plain paragraph: text, emphasis and code spans, with no character that can
#: start HTML, attributes, a link, math, a citation, a table or an entity.
_PLAIN_LINE = re.compile(r"(?! {4}|\t)(?!\s*[#>:|=+%-])[^<>{}\[\]\\$&^~|@]*")
_SHORTCODE = re.compile(
    r'\s*\{\{<\s*vis-video(?:\s+(?:src|poster|captions|alt|record|caption)="[^"]*")+\s*>\}\}\s*'
)
_SHORTCODE_VALUE = re.compile(r'([a-z]+)="([^"]*)"')
#: The figure that ``scripts/generate_explainer_videos.py`` writes.
_FIGURE = re.compile(
    r'\s*<figure(?: class="explainer-video")?(?: id="[\w-]+")?>\s*'
    r"(?:<video(?:\s+(?:controls|playsinline|muted|loop|"
    r'(?:preload|width|height|poster|aria-describedby)="[^"<>]*"))*\s*>'
    r"(?:\s*<(?:source|track)(?:\s+(?:default|"
    r'(?:src|type|kind|srclang|label)="[^"<>]*"))*\s*>)*\s*</video>\s*)?'
    r"<figcaption>(?P<caption>(?:[^<>]|</?(?:strong|em|code)>)*)</figcaption>"
    r'(?:\s*<details(?: id="[\w-]+")?>'
    r"(?:\s*<(?P<part>summary|p)>[^<>]*</(?P=part)>)*\s*</details>)?"
    r"\s*</figure>\s*"
)
_DIV_FENCE = re.compile(r"^ {0,3}:{3,}[ \t]*(?P<info>.*?)[ \t:]*$")
_HEADING = re.compile(r"^(?P<marks>#{1,6})[ \t]")
_UNDERLINE = re.compile(r" {0,3}(?:=+|-+)[ \t]*")
#: The only heading attributes that leave the text of a section as it was.
_PLAIN_HEADING = re.compile(
    r"[^{}]*(?:\{(?:\s*(?:#[\w:.-]+|\.unnumbered|\.unlisted))*\s*\})?[ \t#]*"
)
#: Raw formats that Pandoc's HTML writer copies into the page and that can be read here.
_RAW_HTML = re.compile(r"\{\s*=html[45]?\s*\}", re.IGNORECASE)
#: Fenced blocks known to add no markup: code shown as text, and raw LaTeX or Typst.
_INERT = re.compile(
    r"[\w+-]*|\{(?:\s*(?:[.#][\w:.-]+|[\w-]+=\"[^\"{}<>]*\"))+\s*\}|\{\s*=(?:latex|tex|typst)\s*\}",
    re.IGNORECASE,
)
#: Front matter that wraps the body in something this check does not read.
_WRAPPER_SETTING = re.compile(r"^\s*(?:include-before-body|body-classes)\s*:", re.MULTILINE)
#: Source that a real metadata block has no reason to hold.
_NOT_METADATA = re.compile(r"<|```|~~~|:::")
#: An inline code expression, whose output is unknown.
_INLINE_CELL = re.compile(r"`\{(?:python|r|julia)\}")
#: An autolink, which an HTML parser would read as an element that never closes.
_AUTOLINK = re.compile(r"<(?:https?://|mailto:)[^<>\s]*>")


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


class _OpenElements(HTMLParser):
    """Follow which raw HTML elements and comments are still open."""

    def __init__(self) -> None:
        """Start outside every element."""
        super().__init__(convert_charrefs=True)
        self._stack: list[str] = []
        self._broken = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Open an element that can hold content."""
        if tag not in _VOID_TAGS:
            self._stack.append(tag)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Ignore the slash as a browser does, except inside SVG and MathML."""
        if not {"svg", "math"} & set(self._stack):
            self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        """Close the innermost element; a mis-nested end tag can leave styles applied."""
        if self._stack and self._stack[-1] == tag:
            self._stack.pop()
        elif tag in self._stack:
            self._broken = True

    def read(self, source: str) -> None:
        """Take in source that reaches the page."""
        self.feed(_AUTOLINK.sub("", source) + "<br>")

    @property
    def inside(self) -> bool:
        """True inside an element or comment, or once the nesting cannot be known."""
        return self._broken or bool(self._stack) or bool(self.rawdata)

    def doubt(self) -> None:
        """Record source whose end tags a browser may never see."""
        self._broken = True


class _Page:
    """Walk a page body and collect the disclosures that are visible by construction."""

    def __init__(self) -> None:
        """Start at top level."""
        self.elements = _OpenElements()
        self.found: list[str] = []
        self._divs = 0
        self._tex = 0
        #: Heading level of the section whose attributes may hide it, or 0.
        self._section = 0

    @property
    def _top_level(self) -> bool:
        """True outside every element, div, TeX environment and doubtful section."""
        return not (self.elements.inside or self._divs or self._tex or self._section)

    def markdown(self, lines: Sequence[str]) -> None:
        """Take in one block: lines with no blank line, fence or div marker between."""
        block = "\n".join(lines)
        if not block:
            return
        other_shortcode = "{{<" in block and not _SHORTCODE.fullmatch(block)
        if len(lines) > 1 and _UNDERLINE.fullmatch(lines[1]):
            self._enter_section(1 if "=" in lines[1] else 2, lines[0], after_blank=True)
        if self._top_level:
            self._accept(lines, block)
        hidden_close = any(
            "</" in code["code"] or "-->" in code["code"] for code in _INLINE_CODE.finditer(block)
        )
        indented_close = lines[0].startswith(("    ", "\t")) and "</" in block
        unread = other_shortcode or _INLINE_CELL.search(block)
        if hidden_close or indented_close or unread or "\\<" in block:
            self.elements.doubt()
        self._tex += block.count("\\begin{") - block.count("\\end{")
        self.elements.read(block)

    def _accept(self, lines: Sequence[str], block: str) -> None:
        """Keep a top-level block if it is a shortcode caption or a plain paragraph."""
        if _SHORTCODE.fullmatch(block):
            values = dict(_SHORTCODE_VALUE.findall(block))
            self.found += [values["caption"]] if "caption" in values else []
        elif all(_PLAIN_LINE.fullmatch(line) for line in lines):
            self.found.append(block)

    def heading(self, line: str, after_blank: bool) -> None:
        """Open or leave a section. Pandoc reads a heading only after a blank line."""
        match = _HEADING.match(line)
        if not match:
            return
        self._enter_section(len(match["marks"]), line, after_blank)

    def _enter_section(self, level: int, title: str, after_blank: bool) -> None:
        """Track whether the section under this heading may be hidden."""
        if after_blank and level <= self._section:
            self._section = 0
        if not self._section and not _PLAIN_HEADING.fullmatch(title):
            self._section = level

    def div(self, info: str) -> None:
        """Enter or leave a ``:::`` div."""
        self._divs = self._divs + 1 if info else max(self._divs - 1, 0)

    def fenced(self, info: str, content: str) -> None:
        """Take in a fenced block, and doubt the page after any that cannot be read."""
        if _RAW_HTML.fullmatch(info):
            figure = _FIGURE.fullmatch(content) if info == "{=html}" else None
            if figure and self._top_level:
                self.found.append(html.unescape(re.sub(r"<[^<>]*>", "", figure["caption"])))
            self.elements.read(content)
        elif not _INERT.fullmatch(info):
            # Another raw format, or an executable cell whose output is unknown.
            self.elements.doubt()


def _fence_end(lines: Sequence[str], start: int) -> tuple[str, int] | None:
    """Return the info string and closing line of the fenced block opening at ``start``."""
    fence = _OPENER.match(lines[start])
    if not fence:
        return None
    ticks = fence["ticks"]
    # Pandoc does not open a tilde fence in the middle of a paragraph.
    if ticks.startswith("~") and start and lines[start - 1].strip():
        return None
    closer = re.compile(rf"^ {{0,3}}{ticks[0]}{{{len(ticks)},}}\s*$")
    for index in range(start + 1, len(lines)):
        if closer.match(lines[index]):
            return fence["info"].strip(), index
    return None


def disclosures(content: str) -> list[str]:
    """Return the text of each part of a page that is surely visible to a reader.

    Args:
        content: The page source with its includes expanded.
    """
    if "<style" in content.lower() or _WRAPPER_SETTING.search(content):
        return []
    body = page_body(content).replace("\r\n", "\n")
    if any(_NOT_METADATA.search(block[0]) for block in _METADATA.finditer(body)):
        return []
    lines = _METADATA.sub("", body).split("\n")
    page = _Page()
    block: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        in_comment = page.elements.rawdata
        fence = None if in_comment else _fence_end(lines, index)
        div = None if in_comment else _DIV_FENCE.match(line)
        if fence or div or not line.strip():
            page.markdown(block)
            block = []
            if fence:
                page.fenced(fence[0], "\n".join(lines[index + 1 : fence[1]]))
                index = fence[1]
            elif div:
                page.div(div["info"])
        else:
            if not in_comment:
                page.heading(line, not block)
            block.append(line)
        index += 1
    page.markdown(block)
    return page.found
