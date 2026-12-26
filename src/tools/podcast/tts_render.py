"""Multi-speaker TTS render and per-episode cost/retry log for approved scripts (#6275).

The reviewable script (``episode_script``) is what a human approves; this module is the
render that may spend money only after that approval. A provider synthesizer is injected
(one ``synthesize`` call per turn, routed by speaker to its voice, and the two hosts must be
routed to distinct voices or the render is refused), pronunciation cues are
applied longest-first so ``ZTCF target`` wins over ``ZTCF``, transient failures retry a
bounded number of times, and every attempt is counted in a deterministic ``RenderLog``.
``verify_render_log`` recomputes the expected segments and totals from the script and the
log, so a wrong voice, index or spoken text, or a total that disagrees with its segments,
fails closed. Per-segment cost and byte count are provider data that cannot be recomputed,
so consistently rewritten values are not detected. No network or API key
lives here; a concrete Gemini/multi-speaker provider binds the same protocol elsewhere.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from src.tools.podcast.episode_script import HOSTS, EpisodeScript, apply_cues

MAX_RETRIES_LIMIT = 5
COST_REL_TOLERANCE = 1e-9
COST_ABS_TOLERANCE = 1e-12


class RenderError(ValueError):
    """Raised when a render request, synthesis outcome, or render log breaks its contract.

    ``completed`` holds the segments already rendered (and paid for) when a render aborts.
    """

    completed: tuple[SegmentLog, ...] = ()


class TransientSynthesisError(Exception):
    """Raised by a synthesizer for a retryable provider failure."""


@dataclass(frozen=True)
class SynthesisOutcome:
    """One successful synthesis: encoded audio chunk and its provider cost in USD."""

    audio: bytes
    cost_usd: float


class Synthesizer(Protocol):
    """Provider seam: render one turn's spoken text in one voice."""

    def synthesize(self, *, voice_id: str, speaker: str, spoken_text: str) -> SynthesisOutcome:
        """Return the audio and cost for ``spoken_text`` spoken by ``voice_id``."""
        ...


@dataclass(frozen=True)
class SegmentLog:
    """The counted record of one rendered turn."""

    index: int
    speaker: str
    voice_id: str
    spoken_text: str
    audio_bytes: int
    cost_usd: float


@dataclass(frozen=True)
class RenderLog:
    """Per-episode render accounting: attempts, retries, bytes and cost."""

    lesson_id: str
    segments: tuple[SegmentLog, ...]
    attempts: int
    retries: int
    total_audio_bytes: int
    total_cost_usd: float


@dataclass(frozen=True)
class RenderResult:
    """Concatenated episode audio plus its accounting log."""

    audio: bytes
    log: RenderLog


def _valid_cost(value: object, where: str) -> float:
    """Return ``value`` as a finite non-negative float cost, rejecting bool and non-numbers."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RenderError(f"{where}: cost must be a number, got {value!r}")
    try:
        cost = float(value)
    except OverflowError:
        raise RenderError(f"{where}: cost is too large to be a finite number") from None
    if not math.isfinite(cost) or cost < 0:
        raise RenderError(f"{where}: cost must be finite and non-negative, got {value!r}")
    return cost


def _valid_count(value: object, name: str) -> int:
    """Return ``value`` as an int count in ``[0, MAX_RETRIES_LIMIT]``, rejecting bool/float."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise RenderError(f"{name} must be an integer, got {value!r}")
    if not 0 <= value <= MAX_RETRIES_LIMIT:
        raise RenderError(f"{name} must be between 0 and {MAX_RETRIES_LIMIT}, got {value}")
    return value


def _valid_voices(voices: object) -> dict[str, str]:
    """Return ``voices`` as a mapping of exactly the two hosts to distinct voice ids.

    Two hosts sharing one voice id is not a multi-speaker episode (#6275 deliverable 1): the
    script gate already forces the turns to alternate, so the audio would read as one narrator
    while every record still claimed two hosts. Provider voice ids are matched case and
    whitespace-insensitively because that is how the prebuilt voice names are canonicalised, so
    ``Kore`` and ``kore`` are the same voice and must not pass as two.
    """
    if not isinstance(voices, Mapping) or set(voices) != set(HOSTS):
        raise RenderError(f"voices must map exactly the hosts {HOSTS}, got {voices!r}")
    checked: dict[str, str] = {}
    for host in HOSTS:
        voice = voices[host]
        if not isinstance(voice, str) or not voice.strip():
            raise RenderError(f"voices: {host} voice id must be a non-empty string")
        checked[host] = voice
    if len({voice.strip().casefold() for voice in checked.values()}) != len(HOSTS):
        raise RenderError(
            f"voices must give {', '.join(HOSTS)} distinct voice ids, got {checked!r}"
        )
    return checked


def _spoken_text(script: EpisodeScript, text: str) -> str:
    """Return ``text`` as spoken, applying cues exactly as the script gate does."""
    return apply_cues(text, script.cues)


def _check_outcome(outcome: object, where: str) -> SynthesisOutcome:
    """Return a validated outcome, rejecting wrong types, empty audio and bad costs."""
    if not isinstance(outcome, SynthesisOutcome):
        raise RenderError(f"{where}: synthesizer must return a SynthesisOutcome, got {outcome!r}")
    if not isinstance(outcome.audio, bytes) or not outcome.audio:
        raise RenderError(f"{where}: synthesizer audio must be non-empty bytes")
    return SynthesisOutcome(audio=outcome.audio, cost_usd=_valid_cost(outcome.cost_usd, where))


def _synthesize_segment(
    synthesizer: Synthesizer, voice_id: str, speaker: str, spoken: str, max_retries: int
) -> tuple[SynthesisOutcome, int]:
    """Synthesize one segment, retrying transient failures; return outcome and attempts."""
    attempts = 0
    while True:
        attempts += 1
        try:
            raw = synthesizer.synthesize(voice_id=voice_id, speaker=speaker, spoken_text=spoken)
        except TransientSynthesisError:
            if attempts > max_retries:
                raise RenderError(
                    f"{speaker}: synthesizer retries exhausted after {attempts} attempts"
                ) from None
            continue
        return _check_outcome(raw, speaker), attempts


def render_episode(
    script: EpisodeScript,
    synthesizer: Synthesizer,
    *,
    voices: Mapping[str, str],
    max_retries: int = 2,
) -> RenderResult:
    """Render every turn through its host voice; return concatenated audio and the cost log."""
    if not isinstance(script, EpisodeScript):
        raise RenderError(f"script must be an EpisodeScript, got {script!r}")
    voice_map = _valid_voices(voices)
    retries_allowed = _valid_count(max_retries, "max_retries")
    segments: list[SegmentLog] = []
    chunks: list[bytes] = []
    attempts = 0
    for index, turn in enumerate(script.turns, start=1):
        spoken = _spoken_text(script, turn.text)
        try:
            outcome, used = _synthesize_segment(
                synthesizer, voice_map[turn.speaker], turn.speaker, spoken, retries_allowed
            )
        except RenderError as error:
            error.completed = tuple(segments)
            raise
        except Exception as error:
            # Quota, auth and network failures must not lose the record of paid turns.
            aborted = RenderError(
                f"turn {index} ({turn.speaker}): synthesizer failed with {type(error).__name__}"
            )
            aborted.completed = tuple(segments)
            raise aborted from error
        attempts += used
        chunks.append(outcome.audio)
        segments.append(
            SegmentLog(
                index=index,
                speaker=turn.speaker,
                voice_id=voice_map[turn.speaker],
                spoken_text=spoken,
                audio_bytes=len(outcome.audio),
                cost_usd=outcome.cost_usd,
            )
        )
    log = RenderLog(
        lesson_id=script.lesson_id,
        segments=tuple(segments),
        attempts=attempts,
        retries=attempts - len(segments),
        total_audio_bytes=sum(segment.audio_bytes for segment in segments),
        total_cost_usd=sum(segment.cost_usd for segment in segments),
    )
    return RenderResult(audio=b"".join(chunks), log=log)


def verify_render_log(script: EpisodeScript, log: RenderLog, *, voices: Mapping[str, str]) -> None:
    """Check ``log`` against ``script`` and ``voices``; raise ``RenderError`` on a mismatch."""
    if not isinstance(script, EpisodeScript):
        raise RenderError(f"script must be an EpisodeScript, got {script!r}")
    if not isinstance(log, RenderLog):
        raise RenderError(f"log must be a RenderLog, got {log!r}")
    voice_map = _valid_voices(voices)
    _verify_identity(script, log)
    _verify_segments(script, log, voice_map)
    _verify_totals(log)


def _verify_identity(script: EpisodeScript, log: RenderLog) -> None:
    """Require the log to name this script's lesson."""
    if log.lesson_id != script.lesson_id:
        raise RenderError(
            f"lesson_id mismatch: log names {log.lesson_id!r}, script is {script.lesson_id!r}"
        )


def _verify_segments(script: EpisodeScript, log: RenderLog, voices: dict[str, str]) -> None:
    """Require each logged segment to match the turn, cues and voice it claims to render."""
    if not isinstance(log.segments, tuple) or len(log.segments) != len(script.turns):
        raise RenderError(f"segment count mismatch: script has {len(script.turns)} turns")
    for position, (segment, turn) in enumerate(
        zip(log.segments, script.turns, strict=True), start=1
    ):
        if not isinstance(segment, SegmentLog):
            raise RenderError(f"segment {position}: not a SegmentLog, got {segment!r}")
        expected = _spoken_text(script, turn.text)
        if (
            type(segment.index) is not int
            or segment.index != position
            or segment.speaker != turn.speaker
            or segment.spoken_text != expected
            or segment.voice_id != voices[turn.speaker]
            or not isinstance(segment.audio_bytes, int)
            or isinstance(segment.audio_bytes, bool)
            or segment.audio_bytes <= 0
        ):
            raise RenderError(f"segment {position}: does not match script turn by {turn.speaker!r}")
        _valid_cost(segment.cost_usd, f"segment {position}")


def _verify_totals(log: RenderLog) -> None:
    """Require attempts/retries and byte/cost totals to recompute from the segments."""
    for name in ("attempts", "retries", "total_audio_bytes"):
        value = getattr(log, name)
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise RenderError(f"{name} must be a non-negative integer, got {value!r}")
    if log.attempts != log.retries + len(log.segments):
        raise RenderError(
            f"attempts/retries mismatch: attempts={log.attempts} retries={log.retries} "
            f"segments={len(log.segments)}"
        )
    if log.retries > len(log.segments) * MAX_RETRIES_LIMIT:
        raise RenderError(f"retries exceed the per-segment limit: {log.retries}")
    if log.total_audio_bytes != sum(segment.audio_bytes for segment in log.segments):
        raise RenderError("total_audio_bytes does not recompute from segments")
    expected_cost = sum(float(segment.cost_usd) for segment in log.segments)
    actual_cost = _valid_cost(log.total_cost_usd, "total_cost_usd")
    if not math.isclose(
        actual_cost, expected_cost, rel_tol=COST_REL_TOLERANCE, abs_tol=COST_ABS_TOLERANCE
    ):
        raise RenderError(
            f"total_cost_usd does not recompute from segments: {actual_cost} != {expected_cost}"
        )
