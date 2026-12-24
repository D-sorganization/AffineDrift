"""Two-host episode script contracts for the podcast pipeline (#6275, deliverable 1).

The Gemini drafting and the multi-speaker TTS render live outside this module; what is
decided here is the reviewable artifact a human approves before any render cost is spent.
Exactly two hosts alternate turns and both speak; every claim is cited by a turn, cites a
source passing the fail-closed public allowlist and quotes the passage backing it, which
``source_passages`` binds to that source for the review; acronyms (plural and
hyphenated too), identifiers, digit-letter mixes, math symbols and the units listed in
``UNITS`` (``ZTCF``, ``usga-stimp-roll/1``, ``m/s``, ``kg``, ``%``) carry explicit
spoken-form cues, and an uncued token or dead cue fails the build; every rendered field is a
single line; one objective and one recall question (phrased as a question) are required; ``render_review`` is deterministic, so CI can
freshness-check a review document the way it checks ``podcast/feed.xml``.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Any

import yaml

from src.tools.podcast.allowlist import SourceAllowlist
from src.tools.podcast.source_passages import PassageBinding

LESSON_ID = re.compile(r"ep[0-9]{3}-[a-z0-9-]+")
HOSTS = ("host_a", "host_b")
# Slug ids like "zvcf/2" always carry a slash; the acronym and digit-plus-letter rules
# catch "ZTCF" and "mp3" while leaving plain prose and bare years like "2026" alone.
ACRONYM = re.compile(r"[A-Z]{2,}[0-9]*s?")
TOKEN = re.compile(r"[A-Za-z0-9]+(?:[._/-][A-Za-z0-9]+)*")
# Unit spellings with no digit or slash to give them away; extend as scripts need more.
UNITS = frozenset(
    "kg mg lb lbf Nm mph kph rpm Hz kHz MHz mm cm km ms Pa kPa MPa kW kJ dB deg rad".split()
)
SYMBOL = re.compile(r"[=+*^%<>°±²³×÷·√∑∫∂≈≠≤≥Α-ω]")
REQUIRED_KEYS = {
    "claims",
    "lesson_id",
    "learning_objective",
    "pronunciation_cues",
    "recall_question",
    "title",
    "turns",
}


class ScriptError(ValueError):
    """Raised when an episode script breaks a preparation contract."""


def _require_text(where: str, **fields: object) -> None:
    """Raise ``ScriptError`` on any field that is not a non-empty string; bool is not text."""
    for name, value in fields.items():
        if not isinstance(value, str) or not value.strip():
            raise ScriptError(f"{where}: {name} must be a non-empty string")
        # A line break would let a field forge headings or sources in the review document;
        # a lone surrogate would truncate that document when it fails to encode.
        if len(value.rstrip().splitlines()) > 1:
            raise ScriptError(f"{where}: {name} must be a single line")
        if any("\ud800" <= char <= "\udfff" for char in value):
            raise ScriptError(f"{where}: {name} must be valid Unicode text")


def _needs_cue(token: str) -> bool:
    """Return whether a spoken voice cannot be expected to read ``token`` unaided."""
    if ACRONYM.fullmatch(token) or token in UNITS or "_" in token or "/" in token:
        return True
    return any(char.isdigit() for char in token) and any(char.isalpha() for char in token)


def whole_token_pattern(written: str) -> re.Pattern[str]:
    """Match ``written`` only where it is not glued to a neighbouring letter or digit."""
    head = r"(?<![A-Za-z0-9])" if written[0].isalnum() else ""
    tail = r"(?![A-Za-z0-9])" if written[-1].isalnum() else ""
    return re.compile(head + re.escape(written) + tail)


def apply_cues(text: str, cues: Iterable[tuple[str, str]]) -> str:
    """Return ``text`` with each ``(written, replacement)`` cue applied in a single pass.

    Longer written forms claim their places first and claims never overlap. Every form is
    matched against the original ``text``, so a replacement is literal and is never itself
    rewritten. The script gate and the render both use this, so they cannot disagree about
    which cue applies where.
    """
    claimed: list[tuple[int, int, str]] = []
    for written, replacement in sorted(cues, key=lambda cue: len(cue[0]), reverse=True):
        pattern = whole_token_pattern(written)
        match = pattern.search(text)
        while match:
            start, end = match.span()
            free = all(end <= left or right <= start for left, right, _ in claimed)
            if free:
                claimed.append((start, end, replacement))
            match = pattern.search(text, end if free else start + 1)
    pieces: list[str] = []
    position = 0
    for start, end, replacement in sorted(claimed):
        pieces += (text[position:start], replacement)
        position = end
    return "".join(pieces) + text[position:]


def _uncued(text: str, cues: tuple[tuple[str, str], ...]) -> set[str]:
    """Return the hard-to-speak tokens and symbols in ``text`` that no cue covers."""
    written = [key for key, _ in cues]
    hard: set[str] = set()
    for token in TOKEN.findall(text):
        # Identifiers are cued whole; a hyphenated word ("GPS-based") is judged by its parts.
        parts = [token] if "/" in token or "_" in token else token.split("-")
        hard.update(part for part in parts if _needs_cue(part))
    missing = {
        item for item in hard if not any(whole_token_pattern(item).search(key) for key in written)
    }
    residual = apply_cues(text, [(key, " ") for key in written])
    return missing | set(SYMBOL.findall(residual))


@dataclass(frozen=True)
class Claim:
    """One passage-level assertion, tied to the public source that backs it."""

    ref: str
    text: str
    source_url: str
    passage: str

    def __post_init__(self) -> None:
        """Require a ref, text, source URL and passage that are all non-empty strings."""
        _require_text(
            f"claim {self.ref!r}",
            ref=self.ref,
            text=self.text,
            source_url=self.source_url,
            passage=self.passage,
        )


@dataclass(frozen=True)
class Turn:
    """One spoken block by one host, citing zero or more claim refs."""

    speaker: str
    text: str
    claims: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        """Require a known host, non-empty text and a tuple of claim refs."""
        if self.speaker not in HOSTS:
            raise ScriptError(f"turn speaker must be one of {HOSTS}, got {self.speaker!r}")
        _require_text(self.speaker, text=self.text)
        if not isinstance(self.claims, tuple) or not all(
            isinstance(ref, str) and ref.strip() for ref in self.claims
        ):
            raise ScriptError(f"{self.speaker}: turn claims must be a tuple of non-empty refs")


@dataclass(frozen=True)
class EpisodeScript:
    """A reviewable two-host script: cues, cited claims, alternating dialogue."""

    lesson_id: str
    title: str
    learning_objective: str
    recall_question: str
    cues: tuple[tuple[str, str], ...]
    claims: tuple[Claim, ...]
    turns: tuple[Turn, ...]

    def __post_init__(self) -> None:
        """Enforce every script contract, raising ``ScriptError`` on any violation."""
        if not isinstance(self.lesson_id, str) or not LESSON_ID.fullmatch(self.lesson_id):
            raise ScriptError(f"lesson_id must match {LESSON_ID.pattern!r}, got {self.lesson_id!r}")
        _require_text(
            self.lesson_id,
            title=self.title,
            learning_objective=self.learning_objective,
            recall_question=self.recall_question,
        )
        if not self.recall_question.rstrip().endswith("?"):
            raise ScriptError(f"{self.lesson_id}: recall_question must be phrased as a question")
        self._require_cues()
        self._require_values("claims", Claim, "Claim")
        self._require_values("turns", Turn, "Turn")
        if len({claim.ref for claim in self.claims}) != len(self.claims):
            raise ScriptError(f"{self.lesson_id}: claim refs must be unique")
        self._require_dialogue()

    def _require_values(self, name: str, kind: type, label: str) -> None:
        """Require a non-empty tuple of already-validated values of ``kind``."""
        values = getattr(self, name)
        if (
            not isinstance(values, tuple)
            or not values
            or not all(isinstance(value, kind) for value in values)
        ):
            raise ScriptError(f"{self.lesson_id}: {name} must be a non-empty tuple of {label}")

    def _require_cues(self) -> None:
        """Require unique written forms, each with a distinct non-empty spoken form."""
        self._require_values("cues", tuple, "written/spoken pairs")
        for written, spoken in self.cues:
            _require_text(f"{self.lesson_id}: cue {written!r}", written=written, spoken=spoken)
        forms = [written for written, _ in self.cues]
        if len(set(forms)) != len(forms):
            raise ScriptError(f"{self.lesson_id}: duplicate cue written form")
        if any(written.strip() == spoken.strip() for written, spoken in self.cues):
            raise ScriptError(f"{self.lesson_id}: a cue carries no spoken form")

    def _require_dialogue(self) -> None:
        """Require alternating two-host dialogue that cites every claim and cues every token."""
        speakers = {turn.speaker for turn in self.turns}
        if speakers != set(HOSTS):
            raise ScriptError(f"{self.lesson_id}: both hosts must speak, got {sorted(speakers)}")
        clash = [a.speaker for a, b in pairwise(self.turns) if a.speaker == b.speaker]
        if clash:
            raise ScriptError(f"{self.lesson_id}: hosts must alternate, {clash[0]!r} speaks twice")
        known = {claim.ref for claim in self.claims}
        cited = {ref for turn in self.turns for ref in turn.claims}
        unknown = sorted(cited - known)
        if unknown:
            raise ScriptError(f"{self.lesson_id}: turn cites unknown claim {unknown[0]!r}")
        orphaned = sorted(known - cited)
        if orphaned:
            raise ScriptError(f"{self.lesson_id}: claims never cited: {orphaned}")
        missing = sorted({t for turn in self.turns for t in _uncued(turn.text, self.cues)})
        if missing:
            raise ScriptError(
                f"{self.lesson_id}: uncued equations, units or identifiers: {missing}"
            )
        dead = sorted(
            {
                w
                for w, _ in self.cues
                if not any(whole_token_pattern(w).search(t.text) for t in self.turns)
            }
        )
        if dead:
            raise ScriptError(f"{self.lesson_id}: cues never spoken in any turn: {dead}")


def _text(mapping: dict[str, Any], key: str, where: str) -> str:
    """Return ``mapping[key]`` as a non-empty string or raise ``ScriptError``."""
    value = mapping.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ScriptError(f"{where}: {key} must be a non-empty string")
    return value


def _entries(mapping: dict[str, Any], key: str, where: str) -> list[Any]:
    """Return ``mapping[key]`` as a non-empty list or raise ``ScriptError``."""
    value = mapping.get(key)
    if not isinstance(value, list) or not value:
        raise ScriptError(f"{where}: {key} must be a non-empty list")
    return value


def _exact_mapping(item: Any, keys: set[str], where: str) -> dict[str, Any]:
    """Return ``item`` as a mapping carrying exactly ``keys``."""
    if not isinstance(item, dict) or set(item) != keys:
        raise ScriptError(f"{where} entry needs exactly the keys {sorted(keys)}")
    return item


def _cue_list(raw: dict[str, Any], where: str) -> tuple[tuple[str, str], ...]:
    """Return ``pronunciation_cues`` as ordered ``(written, spoken)`` pairs."""
    pairs = [
        _exact_mapping(item, {"written", "spoken"}, f"{where}: cue")
        for item in _entries(raw, "pronunciation_cues", where)
    ]
    return tuple((_text(pair, "written", where), _text(pair, "spoken", where)) for pair in pairs)


def _claim_list(raw: dict[str, Any], where: str) -> tuple[Claim, ...]:
    """Return ``claims`` as ``Claim`` values with their public sources and passages attached."""
    entries = [
        _exact_mapping(item, {"ref", "text", "source", "passage"}, f"{where}: claim")
        for item in _entries(raw, "claims", where)
    ]
    claims = tuple(
        Claim(
            _text(entry, "ref", where),
            _text(entry, "text", where),
            _text(entry, "source", where),
            _text(entry, "passage", where),
        )
        for entry in entries
    )
    return claims


def _turn_list(raw: dict[str, Any], where: str) -> tuple[Turn, ...]:
    """Return ``turns`` as ``Turn`` values, keeping optional claim refs ordered."""
    turns: list[Turn] = []
    for item in _entries(raw, "turns", where):
        keys = set(item) if isinstance(item, dict) else set()
        if not {"speaker", "text"} <= keys or keys - {"speaker", "text", "claims"}:
            raise ScriptError(f"{where}: turn entry needs speaker and text, optionally claims")
        refs = item.get("claims", [])
        if not isinstance(refs, list) or not all(isinstance(ref, str) for ref in refs):
            raise ScriptError(f"{where}: turn claims must be a list of claim refs")
        turns.append(Turn(_text(item, "speaker", where), _text(item, "text", where), tuple(refs)))
    return tuple(turns)


def load_script(path: Path, allowlist: SourceAllowlist) -> EpisodeScript:
    """Load one episode script YAML, refusing anything the review gate would not approve."""
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or set(raw) != REQUIRED_KEYS:
        raise ScriptError(f"{path}: expected exactly the keys {sorted(REQUIRED_KEYS)}")
    lesson_id = _text(raw, "lesson_id", str(path))
    script = EpisodeScript(
        lesson_id=lesson_id,
        title=_text(raw, "title", lesson_id),
        learning_objective=_text(raw, "learning_objective", lesson_id),
        recall_question=_text(raw, "recall_question", lesson_id),
        cues=_cue_list(raw, lesson_id),
        claims=_claim_list(raw, lesson_id),
        turns=_turn_list(raw, lesson_id),
    )
    for claim in script.claims:
        try:
            allowlist.require(claim.source_url)
        except ValueError as exc:
            raise ScriptError(
                f"{lesson_id}: claim {claim.ref!r} cites a non-public source: {exc}"
            ) from exc
    return script


def _require_bindings(script: EpisodeScript, bindings: tuple[PassageBinding, ...]) -> None:
    """Require exactly one binding per claim, in claim order and for the same source."""
    if not isinstance(bindings, tuple) or not all(isinstance(b, PassageBinding) for b in bindings):
        raise ScriptError(f"{script.lesson_id}: bindings must be a tuple of PassageBinding")
    expected = [(claim.ref, claim.source_url) for claim in script.claims]
    if [(binding.ref, binding.source_url) for binding in bindings] != expected:
        raise ScriptError(f"{script.lesson_id}: bindings must match the claims one-to-one")


def _source_lines(claim: Claim, binding: PassageBinding) -> list[str]:
    """Return the review lines for one claim: its source, its passage and the binding."""
    found = "not checked offline (UpstreamDrift source at a pinned commit)"
    if binding.status == "verified":
        found = f"verified at `{binding.path}:{binding.line}`"
    return [
        f"- {claim.ref}: {claim.text} <{claim.source_url}>",
        f'  - Passage: "{claim.passage.strip()}"',
        f"  - Binding: {found}",
    ]


def render_review(script: EpisodeScript, bindings: tuple[PassageBinding, ...]) -> str:
    """Render the deterministic review document a human approves before any render cost."""
    _require_bindings(script, bindings)
    lines = [
        f"# {script.title}",
        "",
        f"Lesson: `{script.lesson_id}`",
        "",
        f"Learning objective: {script.learning_objective}",
        "",
        f"Recall question: {script.recall_question}",
        "",
        "## Pronunciation Cues",
        "",
        *[f'- `{written}` is read as "{spoken}"' for written, spoken in script.cues],
        "",
        "## Dialogue",
        "",
        *[
            f"{index}. **{turn.speaker}**: {turn.text}{''.join(f' [{r}]' for r in turn.claims)}"
            for index, turn in enumerate(script.turns, start=1)
        ],
        "",
        "## Sources",
        "",
        *[
            line
            for claim, binding in zip(script.claims, bindings, strict=True)
            for line in _source_lines(claim, binding)
        ],
        "",
    ]
    return "\n".join(lines)
