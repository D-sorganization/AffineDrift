"""Bind each podcast claim to a verbatim passage of its source, offline (#6275, deliverable 1).

What is proven: the quoted passage occurs, word for word, in one prose block of the Quarto
source that this repository's working tree holds for the cited site page.

What is not proven: that the deployed page matches the working tree, or that the claim
follows from the passage; that judgement stays with the human reviewer. UpstreamDrift
documents live in another repository, so their passages are reported as not checked and
never as verified. Nothing here uses the network, credentials or fuzzy matching.

YAML metadata, fenced code and HTML comments are never quoted. A code fence that is not at top
level, and a multi-line ``<!--`` after a backtick (perhaps inline code), are refused rather than
matched. The reviewer must rule out the rest at the reported ``path:line``, because these can
still be quoted: indented (4-space) code blocks, ``$$`` display math, raw HTML element bodies
outside fences, and ``:::`` div content, including hidden divs.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from itertools import groupby
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from src.tools.podcast.allowlist import REPO_BLOB_PREFIX, SITE_PREFIX

if TYPE_CHECKING:
    from src.tools.podcast.episode_script import Claim, EpisodeScript

_SITE_PAGE = re.compile(r"(?:/[A-Za-z0-9._-]+)+\.html")
# A top-level opening fence; a backtick info string has no backtick.
_FENCE = re.compile(r" {0,3}(`{3,}(?=[^`]*$)|~{3,}).*")
_HEADING = re.compile(r" {0,3}(#{1,6}(\s.*)?|(-+|=+)\s*)")  # Or an underline or rule.
_COMMENT = re.compile(r"<!--.*?-->")


class PassageError(ValueError):
    """Raised when a claim cannot be bound to a passage of its source."""


@dataclass(frozen=True)
class SourceBlock:
    """One whitespace-normalised prose block and the 1-based line it starts on."""

    line: int
    text: str


@dataclass(frozen=True)
class PassageBinding:
    """Where one claim's passage was found, or that it could not be checked offline."""

    ref: str
    source_url: str
    status: Literal["verified", "not_checked_offline"]
    path: str | None
    line: int | None

    def __post_init__(self) -> None:
        """Refuse a status that the source kind or the location contradicts."""
        _require("ref", self.ref)
        _require("source_url", self.source_url)
        if self.source_url.startswith(REPO_BLOB_PREFIX):
            valid = self.status == "not_checked_offline" and self.path is None and self.line is None
        else:
            _require("path", self.path)
            on_site = self.source_url.startswith(f"{SITE_PREFIX}/") and self.status == "verified"
            valid = on_site and type(self.line) is int and self.line > 0
        if not valid:
            raise PassageError(f"binding {self.ref!r}: status contradicts its source or location")


def _require(name: str, value: object, kind: type = str) -> None:
    """Raise ``PassageError`` unless ``value`` is a ``kind``, and not blank when it is text."""
    if not isinstance(value, kind) or (isinstance(value, str) and not value.strip()):
        raise PassageError(f"{name} must be a non-empty {kind.__name__}, got {value!r}")


def _normalise(text: str) -> str:
    """Collapse every run of whitespace to one space."""
    return " ".join(text.split())


def site_source_path(source_url: str, root: Path) -> Path | None:
    """Return the ``.qmd`` behind a site page, or ``None`` for an UpstreamDrift document."""
    _require("source_url", source_url)
    _require("root", root, Path)
    if source_url.startswith(REPO_BLOB_PREFIX):
        return None
    page = source_url.removeprefix(SITE_PREFIX)
    if page == source_url or not _SITE_PAGE.fullmatch(page):
        raise PassageError(f"not a site page or UpstreamDrift document: {source_url!r}")
    relative = page.removeprefix("/").removesuffix(".html") + ".qmd"
    path = root / relative
    if ".." in relative.split("/") or not path.resolve().is_relative_to(root.resolve()):
        raise PassageError(f"source escapes the repository: {source_url!r}")
    if not path.is_file():
        raise PassageError(f"no repository source {relative} for {source_url!r}")
    return path


def _end(lines: list[str], start: int, closer: str, region: str) -> int:
    """Return the index of the line matching ``closer`` for the region opened at ``start``."""
    for index in range(start + 1, len(lines)):
        if re.fullmatch(closer, lines[index]):
            return index
    raise PassageError(f"line {start + 1}: unterminated {region}")


def _prose_rows(lines: list[str], index: int) -> tuple[list[tuple[int, str]], int]:
    """Return the prose from line ``index``, blank at block ends, and the last line consumed."""
    edge = [(index + 1, "")] if _HEADING.fullmatch(lines[index]) else []
    rows, text = list(edge), _COMMENT.sub("", lines[index])
    while "<!--" in text:
        before = text.partition("<!--")[0]
        if "`" in before:
            raise PassageError(f"line {index + 1}: comment may open inside inline code")
        rows += [(index + 1, before), (index + 1, "")]
        index = _end(lines, index, ".*-->.*", "HTML comment")
        text = _COMMENT.sub("", lines[index].partition("-->")[2])
    rows += [(index + 1, text), *edge]
    for number, prose in rows:
        if "```" in prose or "~~~" in prose:
            where = "a list, block quote or indented block"
            raise PassageError(f"line {number}: fenced code inside {where} is not supported")
    return rows, index


def _prose_lines(lines: list[str]) -> Iterable[tuple[int, str]]:
    """Yield ``(line number, normalised prose)``, with blank prose where a block ends."""
    index, rows = 0, [(0, "")]
    while index < len(lines):
        # Pandoc reads ``---`` as metadata where a block may start, unless a blank line follows,
        # and unlike CommonMark it does not let an indented fence interrupt a paragraph.
        fresh, after = not rows[-1][1].strip(), "".join(lines[index + 1 : index + 2])
        rows = [(index + 1, "")]
        if fresh and after.strip() and lines[index].rstrip() == "---":
            index = _end(lines, index, r"(---|\.\.\.)\s*", "metadata block")
        elif (opening := _FENCE.fullmatch(lines[index])) and (fresh or lines[index][0] != " "):
            closer = rf" {{0,3}}{opening[1]}{opening[1][0]}*[ \t\r]*"
            index = _end(lines, index, closer, "code fence")
        else:
            rows, index = _prose_rows(lines, index)
        yield from ((number, _normalise(prose)) for number, prose in rows)
        index += 1


def source_blocks(text: str) -> tuple[SourceBlock, ...]:
    """Return the prose blocks of a Quarto document, without metadata, code or comments."""
    _require("source text", text)
    rows = _prose_lines(text.removeprefix("\ufeff").split("\n"))
    runs = [list(run) for filled, run in groupby(rows, key=lambda row: bool(row[1])) if filled]
    return tuple(SourceBlock(run[0][0], " ".join(prose for _, prose in run)) for run in runs)


def locate_passage(passage: str, blocks: tuple[SourceBlock, ...]) -> SourceBlock:
    """Return the first block containing ``passage`` verbatim, up to whitespace."""
    _require("passage", passage)
    if not isinstance(blocks, tuple) or not all(isinstance(b, SourceBlock) for b in blocks):
        raise PassageError("blocks must be a tuple of SourceBlock")
    wanted = _normalise(passage)
    for block in blocks:
        if wanted in block.text:
            return block
    raise PassageError(f"passage is not verbatim in any one prose block: {wanted!r}")


def _bind(claim: Claim, root: Path) -> PassageBinding:
    """Bind one claim, verifying its passage when the source is in this repository."""
    path = site_source_path(claim.source_url, root)
    if path is None:
        return PassageBinding(claim.ref, claim.source_url, "not_checked_offline", None, None)
    relative = path.relative_to(root).as_posix()
    try:
        block = locate_passage(claim.passage, source_blocks(path.read_text(encoding="utf-8")))
    except ValueError as exc:  # PassageError, or a source that is not UTF-8
        raise PassageError(f"{relative}: {exc}") from exc
    return PassageBinding(claim.ref, claim.source_url, "verified", relative, block.line)


def bind_passages(script: EpisodeScript, root: Path) -> tuple[PassageBinding, ...]:
    """Return one binding per claim, in order, refusing any site passage that is not verbatim."""
    # Imported here because episode_script imports PassageBinding from this module.
    from src.tools.podcast.episode_script import EpisodeScript

    _require("script", script, EpisodeScript)
    _require("root", root, Path)
    bindings: list[PassageBinding] = []
    for claim in script.claims:
        try:
            bindings.append(_bind(claim, root))
        except PassageError as exc:
            raise PassageError(f"{script.lesson_id}: claim {claim.ref!r}: {exc}") from exc
    return tuple(bindings)
