"""Approval-gated multi-speaker episode rendering and artifact verification (#6275).

Gates ``tts_render.render_episode`` on an up-to-date review file, publishes audio and render
log atomically, and recomputes review freshness, log integrity, and on-disk audio byte length
in :func:`verify_rendered_episode`. Not proven: same-length byte substitution of the MP3 or
provider-reported per-segment costs. No network call or paid API key lives here.
"""

from __future__ import annotations

import stat
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from src.tools.podcast import episode_script, render_log_store, tts_render
from src.tools.podcast.source_passages import PassageBinding
from src.tools.podcast.tts_render import RenderError, RenderLog, RenderResult, Synthesizer


def _expect[T](value: object, kind: type[T], name: str) -> T:
    """Return ``value`` if it is an instance of ``kind``, else raise ``RenderError``."""
    if not isinstance(value, kind):
        raise RenderError(f"{name} must be a {kind.__name__}, got {value!r}")
    return value


@dataclass(frozen=True)
class BoundEpisode:
    """One episode script paired with its verified passage bindings."""

    script: episode_script.EpisodeScript
    bindings: tuple[PassageBinding, ...]

    def __post_init__(self) -> None:
        """Refuse a non-script or bindings that do not match the script one-to-one."""
        _expect(self.script, episode_script.EpisodeScript, "script")
        try:
            episode_script.render_review(self.script, self.bindings)
        except episode_script.ScriptError as error:
            raise RenderError(str(error)) from error


@dataclass(frozen=True)
class RenderTargets:
    """Distinct filesystem paths for one episode's review, audio, and render log."""

    review_path: Path
    audio_path: Path
    log_path: Path

    def __post_init__(self) -> None:
        """Refuse non-Path values or overlapping artifact paths."""
        paths = [
            _expect(getattr(self, name), Path, name).resolve()
            for name in ("review_path", "audio_path", "log_path")
        ]
        if len(set(paths)) != 3:
            raise RenderError("review_path, audio_path and log_path must be distinct files")


@dataclass(frozen=True)
class RenderOptions:
    """Validated host voice routing and retry budget for one render."""

    voices: Mapping[str, str]
    max_retries: int = 2

    def __post_init__(self) -> None:
        """Validate host voices and retry budget, freezing the voice mapping."""
        object.__setattr__(self, "voices", MappingProxyType(tts_render._valid_voices(self.voices)))
        object.__setattr__(
            self, "max_retries", tts_render._valid_count(self.max_retries, "max_retries")
        )


def require_approved_review(episode: BoundEpisode, review_path: Path) -> str:
    """Return the expected review text only when ``review_path`` exists and matches it."""
    _expect(episode, BoundEpisode, "episode")
    _expect(review_path, Path, "review_path")
    expected = episode_script.render_review(episode.script, episode.bindings)
    lesson = episode.script.lesson_id
    if not review_path.is_file():
        raise RenderError(f"{lesson}: approved review file {review_path} is missing")
    try:
        actual = render_log_store._run_past_file_locks(
            lambda: review_path.read_text(encoding="utf-8")
        )
    except (OSError, UnicodeDecodeError) as error:
        raise RenderError(f"{lesson}: cannot read review file {review_path}: {error}") from error
    if actual != expected:
        raise RenderError(f"{lesson}: review file {review_path} is stale; approve before rendering")
    return expected


def _require_audio_length(lesson_id: str, audio_path: Path, expected_bytes: int) -> None:
    """Refuse a missing, non-regular, empty, or wrong-length rendered audio file."""
    try:
        info = render_log_store._run_past_file_locks(audio_path.stat)
    except OSError as error:
        raise RenderError(f"{lesson_id}: audio file {audio_path} is missing: {error}") from error
    if not stat.S_ISREG(info.st_mode):
        raise RenderError(f"{lesson_id}: audio path {audio_path} is not a regular file")
    if info.st_size <= 0 or info.st_size != expected_bytes:
        raise RenderError(
            f"{lesson_id}: audio file {audio_path} has {info.st_size} bytes, "
            f"render log records {expected_bytes}"
        )


def render_approved_episode(
    episode: BoundEpisode,
    synthesizer: Synthesizer,
    targets: RenderTargets,
    options: RenderOptions,
) -> RenderResult:
    """Render an approved episode through ``synthesizer`` and persist audio and log."""
    _expect(episode, BoundEpisode, "episode")
    if not callable(getattr(synthesizer, "synthesize", None)):
        raise RenderError("synthesizer must provide a callable synthesize method")
    _expect(targets, RenderTargets, "targets")
    _expect(options, RenderOptions, "options")
    require_approved_review(episode, targets.review_path)
    result = tts_render.render_episode(
        episode.script, synthesizer, voices=options.voices, max_retries=options.max_retries
    )
    render_log_store.render_log_to_json(result.log)
    render_log_store.write_atomic_bytes(targets.audio_path, result.audio, label="episode audio")
    render_log_store.save_render_log(targets.log_path, result.log)
    return result


def verify_rendered_episode(
    episode: BoundEpisode, targets: RenderTargets, voices: Mapping[str, str]
) -> RenderLog:
    """Recompute and verify the review, stored render log, and on-disk audio length."""
    _expect(episode, BoundEpisode, "episode")
    _expect(targets, RenderTargets, "targets")
    require_approved_review(episode, targets.review_path)
    log = render_log_store.verify_stored_render_log(targets.log_path, episode.script, voices=voices)
    _require_audio_length(episode.script.lesson_id, targets.audio_path, log.total_audio_bytes)
    return log
