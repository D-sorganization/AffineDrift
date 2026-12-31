"""The text of a ``.qmd`` page that a reader of the rendered HTML can see (#6424).

This reads the source, so it errs towards hidden: conditional or collapsed
content, code cells, other-format raw blocks and every shortcode argument except
``caption`` do not count. It cannot see text hidden by a stylesheet rule other
than the classes listed here, by positioning it off screen or behind a tab.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping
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
_HIDDEN_CLASSES = frozenset(
    {"collapse", "content-hidden", "content-visible", "d-none", "hidden", "invisible", "sr-only"}
    | {"visually-hidden"}
)
_HIDING_STYLE = re.compile(
    r"display\s*:\s*none|visibility\s*:\s*hidden|(?:opacity|font-size)\s*:\s*0(?![.\d])",
    re.IGNORECASE,
)

_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_FENCE_LINE = re.compile(r"^\s*(?P<ticks>`{3,}(?=[^`]*$)|~{3,})(?P<info>.*)$")
_DIV_LINE = re.compile(r"^\s*:{3,}(?P<info>.*)$")
_INLINE_CODE = re.compile(r"(`+)(?!`)(?:(?!\n[ \t]*\n).)+?(?<!`)\1(?!`)", re.DOTALL)
_REFERENCE_DEFINITION = re.compile(r"^ {0,3}\[(?!\^)[^\]\n]+\]:[ \t].*$", re.MULTILINE)
_LINK_TARGET = re.compile(r"(?<=\])\((?:[^()\"]|\"[^\"]*\"|\([^()\"]*\))*\)")
_ATTRIBUTE_BLOCK = re.compile(r"(?<=\])\{(?!\{)(?P<attrs>(?:[^{}\"']|\"[^\"]*\"|'[^']*')*)\}")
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
        or bool(_HIDING_STYLE.search(attrs.get("style") or ""))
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
        if tag not in _VOID_TAGS:
            values = dict(attrs)
            collapsed = tag == "details" and "open" not in values
            self._open.append((tag, _hides(tag, values), collapsed))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Open the element: browsers ignore the slash on a non-void HTML element."""
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        """Close the nearest matching element and anything left open inside it."""
        for index in range(len(self._open) - 1, -1, -1):
            if self._open[index][0] == tag:
                del self._open[index:]
                return

    def handle_data(self, data: str) -> None:
        """Keep the data if a reader can see it."""
        children = [tag for tag, _, _ in self._open[1:]] + [""]
        if not any(
            # A closed <details> still shows its <summary>.
            hidden or (collapsed and child != "summary")
            for (_, hidden, collapsed), child in zip(self._open, children, strict=False)
        ):
            self.parts.append(data)


def _unfenced_lines(content: str) -> Iterator[tuple[bool, str]]:
    """Yield ``(is_markdown, line)``; of fenced blocks only raw ``{=html}`` is kept."""
    fence = ""
    raw_html = False
    for line in content.splitlines():
        marker = _FENCE_LINE.match(line)
        if fence:
            if marker and marker["ticks"].startswith(fence) and not marker["info"].strip():
                fence = ""
            elif raw_html:
                yield False, line
        elif marker:
            fence = marker["ticks"]
            raw_html = marker["info"].replace(" ", "") == "{=html}"
        else:
            yield True, line


def _displayed_lines(content: str) -> Iterator[tuple[bool, str]]:
    """Drop fenced divs that hide their content, with everything inside them."""
    divs: list[bool] = []
    for is_markdown, line in _unfenced_lines(content):
        div = _DIV_LINE.match(line) if is_markdown else None
        if div is None:
            if not any(divs):
                yield is_markdown, line
            continue
        info = div["info"].strip().rstrip(":").strip()
        if info:
            divs.append(_attributes_hide(info))
        elif divs:
            divs.pop()


def _span_start(text: str, end: int) -> int:
    """Return where the bracketed span closing just before ``end`` begins."""
    depth = 0
    for index in range(end - 1, -1, -1):
        depth += {"]": 1, "[": -1}.get(text[index], 0)
        if depth == 0:
            return index
    return end


def _displayed_markdown(text: str) -> str:
    """Drop link targets, attribute lists and hidden spans from Markdown."""
    text = _INLINE_CODE.sub(lambda match: match[0].replace("<", "&lt;"), text)
    text = _LINK_TARGET.sub("", _REFERENCE_DEFINITION.sub("", text))
    position = 0
    while match := _ATTRIBUTE_BLOCK.search(text, position):
        position = match.start()
        if _attributes_hide(match["attrs"]):
            position = _span_start(text, position)
        text = text[:position] + text[match.end() :]
    return text


def _shortcode_caption(match: re.Match[str]) -> str:
    """Return the only shortcode argument that is displayed."""
    return " ".join(double or single for double, single in _CAPTION.findall(match[0]))


def visible_text(content: str) -> str:
    """Return the displayed text of a page body, with whitespace collapsed."""
    lines = _displayed_lines(_COMMENT.sub("", content))
    runs = []
    for is_markdown, group in groupby(lines, key=itemgetter(0)):
        run = "\n".join(line for _, line in group)
        runs.append(_displayed_markdown(run) if is_markdown else run)
    text = "\n".join(runs)
    text = _SHORTCODE.sub(_shortcode_caption, text)
    parser = _DisplayedText()
    parser.feed(_STRAY_LESS_THAN.sub("&lt;", text))
    parser.close()
    return " ".join("".join(parser.parts).split())
