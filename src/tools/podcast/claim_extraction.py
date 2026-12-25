"""Extract passage-level claim candidates from allowlisted articles, offline (#6275).

Deliverable 1 starts by pulling source-backed claims out of the allowlisted AffineDrift
articles, so no episode sentence is written before its article is chosen. What is extracted
is a whole prose sentence, quoted verbatim, that a spoken voice needs preparation for: an
equation symbol, a unit, an acronym or an identifier (``ZTCF``, ``m/s``, ``\u2248``). A sentence
carrying none of those is narration, not a claim, and is left alone.

What is not decided here: whether the claim is worth an episode, which host says it, and the
spoken form of each hard token. Those stay with the human reviewer, who rewrites ``text`` and
adds ``pronunciation_cues`` before ``episode_script`` will accept the script. Nothing here
uses the network, credentials or fuzzy matching; a passage that is not verbatim in its own
article is refused, never repaired.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.tools.podcast.allowlist import SITE_PREFIX, SourceAllowlist
from src.tools.podcast.episode_script import SYMBOL, TOKEN, Claim, needs_cue
from src.tools.podcast.source_passages import PassageError, site_source_path, source_blocks

# A sentence ends at terminal punctuation followed by whitespace; abbreviations are rare
# enough in these articles that the human reviewer can drop a fragment they dislike.
_SENTENCE = re.compile(r"(?<=[.!?])\s+")
# Markdown and TeX a spoken voice would read out literally, so never quoted as a claim.
_MARKUP = "*`[]<>|${}"
# A Quarto cross-reference or citation label, e.g. ``@eq-appendix_com`` or ``@smith2019``.
CROSS_REFERENCE = re.compile(r"@[A-Za-z0-9_-]")
# Pandoc emphasis: an underscore run bounding the word, unlike the one inside ``a_b``.
_EMPHASIS = re.compile(r"(?<!\w)_{1,}(?=\S).*?(?<=\S)_{1,}(?!\w)")
_TERMINAL = ".!?"
# Smallest values the contract admits: a 4-word quote and a one-claim budget.
_MINIMUM = {"min_words": 4, "max_claims": 1}


class ExtractionError(ValueError):
    """Raised for invalid extraction limits, an unreadable page, or a page with no claim."""


@dataclass(frozen=True)
class ExtractionLimits:
    """Bounds on one extraction run: the shortest quote and the total claim budget."""

    min_words: int = 8
    max_claims: int = 10

    def __post_init__(self) -> None:
        """Refuse any bound that is not an int at least as large as the contract minimum."""
        for name, floor in _MINIMUM.items():
            value = getattr(self, name)
            if type(value) is not int or value < floor:
                raise ExtractionError(f"{name} must be an int >= {floor}, got {value!r}")


def carries_anchor(sentence: str) -> bool:
    """Return whether a spoken voice needs preparation for this sentence."""
    _require_text("sentence", sentence)
    # A hyphenated word is judged by its parts, as the script gate judges it.
    parts = [
        part
        for token in TOKEN.findall(sentence)
        for part in ([token] if "/" in token or "_" in token else token.split("-"))
        if part
    ]
    return any(needs_cue(part) for part in parts) or bool(SYMBOL.search(sentence))


def carries_markup(sentence: str) -> bool:
    """Return whether ``sentence`` holds markup or TeX a voice would read out literally."""
    _require_text("sentence", sentence)
    return (
        any(mark in sentence for mark in _MARKUP)
        or CROSS_REFERENCE.search(sentence) is not None
        or _EMPHASIS.search(sentence) is not None
    )


def _require_text(name: str, value: object) -> None:
    """Raise ``ExtractionError`` unless ``value`` is a non-empty string."""
    if not isinstance(value, str) or not value.strip():
        raise ExtractionError(f"{name} must be a non-empty string, got {value!r}")


def quotable_sentences(text: str, min_words: int) -> tuple[str, ...]:
    """Return the whole, markdown-free, anchor-bearing sentences of one normalised block."""
    _require_text("block text", text)
    if type(min_words) is not int or min_words < _MINIMUM["min_words"]:
        raise ExtractionError(
            f"min_words must be an int >= {_MINIMUM['min_words']}, got {min_words!r}"
        )
    sentences = []
    for sentence in _SENTENCE.split(text):
        sentence = sentence.strip()
        if len(sentence.split()) < min_words or not sentence[0].isalpha():
            continue
        if sentence[-1] not in _TERMINAL or carries_markup(sentence):
            continue
        if carries_anchor(sentence):
            sentences.append(sentence)
    return tuple(sentences)


def _page_claims(url: str, path: Path, limits: ExtractionLimits, budget: int) -> list[Claim]:
    """Return up to ``budget`` claims from one page, in document order."""
    stem = url.removeprefix(SITE_PREFIX).removeprefix("/").removesuffix(".html").replace("/", "-")
    try:
        blocks = source_blocks(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:  # unreadable source, or one that is not UTF-8
        raise ExtractionError(f"{stem}: cannot read {path.as_posix()}: {exc}") from exc
    claims: list[Claim] = []
    for block in blocks:
        for sentence in quotable_sentences(block.text, limits.min_words):
            if len(claims) == budget:
                return claims
            # The candidate carries its passage as the provisional text; the reviewer
            # rewrites the spoken line before the script gate will accept it.
            claims.append(Claim(f"{stem}-{len(claims) + 1:02d}", sentence, url, sentence))
    return claims


def extract_claims(
    root: Path, allowlist: SourceAllowlist, limits: ExtractionLimits | None = None
) -> tuple[Claim, ...]:
    """Return the claim candidates of every allowlisted article, earliest page first."""
    if not isinstance(root, Path) or not root.is_dir():
        raise ExtractionError(f"root must be an existing directory, got {root!r}")
    if not isinstance(allowlist, SourceAllowlist):
        raise ExtractionError(
            f"allowlist must be a SourceAllowlist, got {type(allowlist).__name__}"
        )
    limits = ExtractionLimits() if limits is None else limits
    if not isinstance(limits, ExtractionLimits):
        raise ExtractionError(f"limits must be an ExtractionLimits, got {type(limits).__name__}")
    claims: list[Claim] = []
    for page in sorted(allowlist.site_paths):
        url = f"{SITE_PREFIX}{page}"
        try:
            path = site_source_path(url, root)
        except PassageError as exc:
            raise ExtractionError(f"allowlisted page has no repository source: {exc}") from exc
        if path is None:
            raise ExtractionError(f"allowlisted page is not a site page: {url!r}")
        claims += _page_claims(url, path, limits, limits.max_claims - len(claims))
        if len(claims) == limits.max_claims:
            break
    if not claims:
        raise ExtractionError(
            f"no quotable claim in any allowlisted page ({len(allowlist.site_paths)} pages); "
            "add a source, or lower min_words"
        )
    return tuple(claims)


def claims_mapping(claims: tuple[Claim, ...]) -> list[dict[str, Any]]:
    """Return claims as the script YAML mappings ``episode_script`` loads, in order."""
    if not isinstance(claims, tuple) or not claims or not all(isinstance(c, Claim) for c in claims):
        raise ExtractionError("claims must be a non-empty tuple of Claim")
    return [
        {"ref": claim.ref, "text": claim.text, "source": claim.source_url, "passage": claim.passage}
        for claim in claims
    ]
