"""Durable, tamper-evident per-episode cost/retry records (#6275, deliverable 1).

``render_episode`` returns a ``RenderLog`` in memory; without a written record an episode's
spent money and retries leave no trace once the process exits. This module writes a
``RenderLog`` as deterministic JSON (byte-stable, so CI can freshness-check a committed
record) and reads one back from an untrusted file, validating every field at the boundary:
bool is not an integer, NaN/Infinity are not numbers, indices run 1..n, and a record never
carries missing or extra keys. ``verify_stored_render_log`` then recomputes the verdict from
the approved script and the host voices, so the file is never trusted for what it asserts
about the render. As in ``tts_render.verify_render_log``, per-segment cost and byte count
are provider data that cannot be recomputed; what a forged record cannot survive here is a
wrong voice, spoken text, identity, index or a total that disagrees with its segments.
"""

from __future__ import annotations

import contextlib
import json
import os
import tempfile
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from src.tools.podcast.episode_script import EpisodeScript
from src.tools.podcast.tts_render import (
    RenderError,
    RenderLog,
    SegmentLog,
    _valid_cost,
    verify_render_log,
)

LOG_KEYS = frozenset(
    {"lesson_id", "segments", "attempts", "retries", "total_audio_bytes", "total_cost_usd"}
)
SEGMENT_KEYS = frozenset({"index", "speaker", "voice_id", "spoken_text", "audio_bytes", "cost_usd"})

LOCK_RETRY_ATTEMPTS = 8
LOCK_RETRY_BASE_SECONDS = 0.01


def _run_past_file_locks[T](action: Callable[[], T]) -> T:
    """Run ``action``, retrying transient Windows file locks with exponential backoff.

    Windows raises ``PermissionError`` (WinError 5) when a record is renamed over while a
    reader still has it open, and when a record is opened while a writer is renaming over
    it; POSIX renames are unaffected by open handles. Those handles are short-lived here,
    so a bounded retry restores the whole-or-previous contract on Windows. Once the budget
    is spent the last error propagates, so a permanently locked or permission-denied file
    still fails closed.
    """
    for attempt in range(LOCK_RETRY_ATTEMPTS):
        try:
            return action()
        except PermissionError:
            if attempt == LOCK_RETRY_ATTEMPTS - 1:
                raise
            time.sleep(LOCK_RETRY_BASE_SECONDS * (2**attempt))
    raise RenderError("LOCK_RETRY_ATTEMPTS must be positive")


def _reject_constant(name: str) -> float:
    """Fail closed on the non-finite JSON literals ``NaN``/``Infinity``/``-Infinity``."""
    raise RenderError(f"render log JSON constant {name!r} is not a finite number")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Fail closed on duplicate JSON keys, which would otherwise silently keep the last."""
    result = dict(pairs)
    if len(result) != len(pairs):
        raise RenderError("render log JSON object repeats a key")
    return result


def _as_int(value: object, where: str, minimum: int) -> int:
    """Return ``value`` as an int at least ``minimum``; bool is not an integer."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise RenderError(f"{where}: expected an integer, got {value!r}")
    if value < minimum:
        raise RenderError(f"{where}: expected at least {minimum}, got {value}")
    return value


def _as_text(value: object, where: str) -> str:
    """Return ``value`` as a non-blank string or raise ``RenderError``."""
    if not isinstance(value, str) or not value.strip():
        raise RenderError(f"{where}: expected a non-empty string, got {value!r}")
    return value


def _as_mapping(value: object, keys: frozenset[str], where: str) -> dict[str, Any]:
    """Return ``value`` as a mapping carrying exactly ``keys``."""
    if not isinstance(value, dict) or frozenset(value) != keys:
        raise RenderError(f"{where}: expected exactly the keys {sorted(keys)}")
    return {str(key): item for key, item in value.items()}


def _checked_segment(segment: object, position: int) -> dict[str, Any]:
    """Return one SegmentLog as a JSON-ready dict, validating every field."""
    where = f"segment {position}"
    if not isinstance(segment, SegmentLog):
        raise RenderError(f"{where}: expected a SegmentLog, got {segment!r}")
    _as_int(segment.index, f"{where}: index", position)
    if segment.index != position:
        raise RenderError(f"{where}: indices must run 1..n, got {segment.index}")
    return {
        "index": segment.index,
        "speaker": _as_text(segment.speaker, f"{where}: speaker"),
        "voice_id": _as_text(segment.voice_id, f"{where}: voice_id"),
        "spoken_text": _as_text(segment.spoken_text, f"{where}: spoken_text"),
        "audio_bytes": _as_int(segment.audio_bytes, f"{where}: audio_bytes", 1),
        "cost_usd": _valid_cost(segment.cost_usd, where),
    }


def _checked_log(log: RenderLog) -> dict[str, Any]:
    """Return ``log`` as a validated JSON-ready payload."""
    if not isinstance(log, RenderLog):
        raise RenderError(f"log must be a RenderLog, got {log!r}")
    if not isinstance(log.segments, tuple) or not log.segments:
        raise RenderError(f"{log.lesson_id}: segments must be a non-empty tuple")
    return {
        "lesson_id": _as_text(log.lesson_id, "lesson_id"),
        "segments": [
            _checked_segment(segment, position)
            for position, segment in enumerate(log.segments, start=1)
        ],
        "attempts": _as_int(log.attempts, "attempts", 0),
        "retries": _as_int(log.retries, "retries", 0),
        "total_audio_bytes": _as_int(log.total_audio_bytes, "total_audio_bytes", 0),
        "total_cost_usd": _valid_cost(log.total_cost_usd, "total_cost_usd"),
    }


def render_log_to_json(log: RenderLog) -> str:
    """Return the deterministic JSON body for ``log`` (sorted keys, trailing newline)."""
    return json.dumps(_checked_log(log), indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def _sync_directory(directory: Path) -> None:
    """Flush ``directory``'s entries to disk so a completed rename survives a crash.

    Windows cannot open a directory for fsync, so there the step is skipped.
    """
    if os.name == "nt":
        return
    descriptor = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def save_render_log(path: Path, log: RenderLog) -> None:
    """Write ``log`` to ``path`` atomically and durably, validating it fully beforehand.

    The body goes to a sibling temp file that is renamed over ``path``, so a concurrent
    reader sees the previous record whole or the new record whole, never a half file. The
    temp file is fsynced before the rename and the directory after it, so a crash cannot
    leave an empty or short record under the final name. On Windows the rename (and a
    reader's open) can be briefly denied while the other side holds the file, so the
    rename is retried within :func:`_run_past_file_locks`. A failure up to and including
    the rename keeps the previous record; a failed directory sync raises with the new
    record already in place but not confirmed durable.
    """
    text = render_log_to_json(log)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temp_name = tempfile.mkstemp(
            dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
        )
    except OSError as error:
        raise RenderError(f"cannot write render log {path}: {error}") from error
    temp_path = Path(temp_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        _run_past_file_locks(lambda: os.replace(temp_path, path))
    except OSError as error:
        raise RenderError(f"cannot write render log {path}: {error}") from error
    finally:
        with contextlib.suppress(OSError):
            temp_path.unlink(missing_ok=True)
    try:
        _sync_directory(path.parent)
    except OSError as error:
        raise RenderError(
            f"render log {path} written but not confirmed durable: {error}"
        ) from error


def _segment_from(payload: object, position: int) -> SegmentLog:
    """Return one JSON entry as a validated ``SegmentLog``."""
    where = f"segment {position}"
    entry = _as_mapping(payload, SEGMENT_KEYS, where)
    return SegmentLog(
        index=_as_int(entry["index"], f"{where}: index", 1),
        speaker=_as_text(entry["speaker"], f"{where}: speaker"),
        voice_id=_as_text(entry["voice_id"], f"{where}: voice_id"),
        spoken_text=_as_text(entry["spoken_text"], f"{where}: spoken_text"),
        audio_bytes=_as_int(entry["audio_bytes"], f"{where}: audio_bytes", 1),
        cost_usd=_valid_cost(entry["cost_usd"], where),
    )


def load_render_log(path: Path) -> RenderLog:
    """Read a render log written by :func:`save_render_log` from untrusted JSON."""
    try:
        text = _run_past_file_locks(lambda: path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as error:
        raise RenderError(f"cannot read render log {path}: {error}") from error
    try:
        payload = json.loads(
            text, parse_constant=_reject_constant, object_pairs_hook=_unique_object
        )
    except (ValueError, RecursionError) as error:
        raise RenderError(f"{path}: not valid JSON: {error}") from error
    root = _as_mapping(payload, LOG_KEYS, str(path))
    raw_segments = root["segments"]
    if not isinstance(raw_segments, list) or not raw_segments:
        raise RenderError(f"{path}: segments must be a non-empty list, got {raw_segments!r}")
    segments = tuple(
        _segment_from(entry, position) for position, entry in enumerate(raw_segments, start=1)
    )
    for position, segment in enumerate(segments, start=1):
        if segment.index != position:
            raise RenderError(f"{path}: segment indices must run 1..n, got {segment.index}")
    return RenderLog(
        lesson_id=_as_text(root["lesson_id"], f"{path}: lesson_id"),
        segments=segments,
        attempts=_as_int(root["attempts"], f"{path}: attempts", 0),
        retries=_as_int(root["retries"], f"{path}: retries", 0),
        total_audio_bytes=_as_int(root["total_audio_bytes"], f"{path}: total_audio_bytes", 0),
        total_cost_usd=_valid_cost(root["total_cost_usd"], f"{path}: total_cost_usd"),
    )


def verify_stored_render_log(
    path: Path, script: EpisodeScript, *, voices: Mapping[str, str]
) -> RenderLog:
    """Return the stored log only after recomputing its verdict against ``script``."""
    if not isinstance(script, EpisodeScript):
        raise RenderError(f"script must be an EpisodeScript, got {script!r}")
    log = load_render_log(path)
    verify_render_log(script, log, voices=voices)
    return log
