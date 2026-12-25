"""Durable per-episode cost/retry records for approved renders (#6275, deliverable 1)."""

from __future__ import annotations

import json
import math
import os
import stat
import threading
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
import yaml

from src.tools.podcast.allowlist import SourceAllowlist
from src.tools.podcast.episode_script import load_script
from src.tools.podcast.render_log_store import (
    load_render_log,
    render_log_to_json,
    save_render_log,
    verify_stored_render_log,
)
from src.tools.podcast.tts_render import RenderError, SynthesisOutcome, render_episode

pytestmark = pytest.mark.unit

PUTTING = "https://affinedrift.com/articles/putting-roll-models.html"
DRIFT = "https://affinedrift.com/articles/drift-control-ratio.html"
PUBLIC = SourceAllowlist(
    site_paths=frozenset(
        {"/articles/putting-roll-models.html", "/articles/drift-control-ratio.html"}
    ),
    repo_revisions=frozenset(),
    repo_files=frozenset(),
    repo_directories=(),
)
VOICES = {"host_a": "voice-a", "host_b": "voice-b"}


def _script(tmp_path: Path) -> Any:
    c1 = "Eleven private putting models collapsed into one core."
    c2 = "Shaft load scales with the speed of the head."
    raw: dict[str, Any] = {
        "lesson_id": "ep002-shaft-rebound",
        "title": "When the Shaft Rebounds",
        "learning_objective": "Explain how a rebounding shaft changes the delivered loft.",
        "recall_question": "Which two quantities decide the delivered loft?",
        "pronunciation_cues": [
            {"written": "ZTCF target", "spoken": "zee tee target"},
            {"written": "ZTCF", "spoken": "zee tee see eff"},
            {"written": "m/s", "spoken": "meters per second"},
        ],
        "claims": [
            {"ref": "c1", "text": c1, "source": PUTTING, "passage": c1},
            {"ref": "c2", "text": c2, "source": DRIFT, "passage": c2},
        ],
        "turns": [
            {"speaker": "host_a", "text": "Welcome. The ZTCF target matters.", "claims": ["c1"]},
            {
                "speaker": "host_b",
                "text": "Name the ZTCF first, then the speed in m/s.",
                "claims": ["c1"],
            },
            {
                "speaker": "host_a",
                "text": "Speed loads the shaft before rebound.",
                "claims": ["c2"],
            },
            {"speaker": "host_b", "text": "So loft follows speed and rebound.", "claims": ["c2"]},
        ],
    }
    path = tmp_path / "ep002.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return load_script(path, PUBLIC)


class FakeSynth:
    """Deterministic synthesizer returning fixed audio bytes and cost."""

    def synthesize(self, *, voice_id: str, speaker: str, spoken_text: str) -> Any:
        return SynthesisOutcome(audio=b"mp3-bytes", cost_usd=0.25)


def _log(tmp_path: Path) -> Any:
    return render_episode(_script(tmp_path), FakeSynth(), voices=VOICES).log


def _broken(tmp_path: Path, mutate: Callable[[dict[str, Any]], None]) -> Path:
    """Write a mutated genuine log so readers must refuse the forged record."""
    payload = json.loads(render_log_to_json(_log(tmp_path)))
    mutate(payload)
    path = tmp_path / "ep002.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_roundtrip_preserves_every_field(tmp_path: Path) -> None:
    log = _log(tmp_path)
    path = tmp_path / "ep002.json"
    save_render_log(path, log)
    assert load_render_log(path) == log


def test_saved_file_is_byte_deterministic(tmp_path: Path) -> None:
    log = _log(tmp_path)
    first = tmp_path / "a.json"
    save_render_log(first, log)
    save_render_log(tmp_path / "b.json", log)
    assert first.read_bytes() == (tmp_path / "b.json").read_bytes()
    keys = list(json.loads(first.read_text(encoding="utf-8")))
    assert keys == sorted(keys)


def test_save_creates_missing_parent_directories(tmp_path: Path) -> None:
    path = tmp_path / "logs" / "ep002.json"
    save_render_log(path, _log(tmp_path))
    assert path.is_file()


@pytest.mark.parametrize("bad_value", [math.nan, math.inf, -0.5, True, "0.25"])
def test_save_refuses_invalid_totals_and_writes_nothing(tmp_path: Path, bad_value: Any) -> None:
    log = replace(_log(tmp_path), total_cost_usd=bad_value)
    path = tmp_path / "ep002.json"
    with pytest.raises(RenderError):
        save_render_log(path, log)
    assert not path.exists()


def test_save_refuses_empty_segment_tuple(tmp_path: Path) -> None:
    with pytest.raises(RenderError):
        save_render_log(tmp_path / "ep.json", replace(_log(tmp_path), segments=()))


def test_save_refuses_segment_index_disorder(tmp_path: Path) -> None:
    log = _log(tmp_path)
    forged = replace(log.segments[0], index=9)
    with pytest.raises(RenderError):
        save_render_log(tmp_path / "ep.json", replace(log, segments=(forged, *log.segments[1:])))


def test_load_refuses_missing_file(tmp_path: Path) -> None:
    with pytest.raises(RenderError):
        load_render_log(tmp_path / "absent.json")


@pytest.mark.parametrize("body", ["not json {", "[1, 2]"])
def test_load_refuses_unparsable_or_non_object_bodies(tmp_path: Path, body: str) -> None:
    path = tmp_path / "broken.json"
    path.write_text(body, encoding="utf-8")
    with pytest.raises(RenderError):
        load_render_log(path)


@pytest.mark.parametrize("literal", ["NaN", "Infinity", "-Infinity"])
def test_load_refuses_nonfinite_json_constants(tmp_path: Path, literal: str) -> None:
    text = render_log_to_json(_log(tmp_path)).replace('"cost_usd": 0.25', f'"cost_usd": {literal}')
    path = tmp_path / "ep002.json"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(RenderError):
        load_render_log(path)


@pytest.mark.parametrize(
    "mutate",
    [
        pytest.param(lambda p: p.pop("segments"), id="missing-key"),
        pytest.param(lambda p: p.update(extra=1), id="extra-key"),
        pytest.param(lambda p: p.update(lesson_id=""), id="empty-lesson-id"),
        pytest.param(lambda p: p.update(segments=[]), id="empty-segments"),
        pytest.param(lambda p: p.update(segments="none"), id="segments-not-list"),
        pytest.param(lambda p: p.update(attempts=True), id="bool-attempts"),
        pytest.param(lambda p: p.update(attempts=4.0), id="float-attempts"),
        pytest.param(lambda p: p.update(retries=-1), id="negative-retries"),
        pytest.param(lambda p: p.update(total_audio_bytes="36"), id="string-bytes"),
        pytest.param(lambda p: p.update(total_cost_usd=-0.5), id="negative-cost"),
        pytest.param(lambda p: p["segments"][0].update(index=0), id="zero-index"),
        pytest.param(lambda p: p["segments"][1].update(index=3), id="skipped-index"),
        pytest.param(lambda p: p["segments"][0].update(index="1"), id="string-index"),
        pytest.param(lambda p: p["segments"][0].update(speaker=" "), id="blank-speaker"),
        pytest.param(lambda p: p["segments"][0].update(voice_id=None), id="null-voice"),
        pytest.param(lambda p: p["segments"][2].update(spoken_text=123), id="numeric-text"),
        pytest.param(lambda p: p["segments"][0].update(audio_bytes=0), id="zero-segment-bytes"),
        pytest.param(lambda p: p["segments"][0].update(audio_bytes=True), id="bool-byte-count"),
        pytest.param(lambda p: p["segments"][0].pop("cost_usd"), id="segment-missing-key"),
        pytest.param(lambda p: p["segments"][0].update(extra=0), id="segment-extra-key"),
    ],
)
def test_load_refuses_broken_records(tmp_path: Path, mutate: Callable[[Any], None]) -> None:
    with pytest.raises(RenderError):
        load_render_log(_broken(tmp_path, mutate))


def test_verify_stored_accepts_the_genuine_record(tmp_path: Path) -> None:
    script = _script(tmp_path)
    log = _log(tmp_path)
    path = tmp_path / "ep002.json"
    save_render_log(path, log)
    assert verify_stored_render_log(path, script, voices=VOICES) == log


@pytest.mark.parametrize(
    "mutate",
    [
        pytest.param(lambda p: p.update(lesson_id="ep999-forged"), id="wrong-lesson"),
        pytest.param(lambda p: p["segments"][0].update(voice_id="voice-x"), id="wrong-voice"),
        pytest.param(
            lambda p: p["segments"][1].update(spoken_text="nothing like the script"),
            id="wrong-spoken-text",
        ),
        pytest.param(lambda p: p["segments"][2].update(cost_usd=0.75), id="cost-total-disagrees"),
        pytest.param(lambda p: p["segments"][3].update(audio_bytes=1), id="bytes-total-disagrees"),
        pytest.param(lambda p: p.update(retries=995, attempts=999), id="absurd-retry-accounting"),
    ],
)
def test_verify_stored_refuses_forged_records(
    tmp_path: Path, mutate: Callable[[Any], None]
) -> None:
    script = _script(tmp_path)
    _log(tmp_path)
    path = _broken(tmp_path, mutate)
    with pytest.raises(RenderError):
        verify_stored_render_log(path, script, voices=VOICES)


def test_verify_stored_refuses_wrong_script_type(tmp_path: Path) -> None:
    path = tmp_path / "ep002.json"
    save_render_log(path, _log(tmp_path))
    with pytest.raises(RenderError):
        verify_stored_render_log(path, "not-a-script", voices=VOICES)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "body",
    [b"\xff\xfe{", b"[" * 200_000, b'{"retries": 5, "retries": 0}'],
    ids=["non-utf8", "deep-nesting", "duplicate-key"],
)
def test_load_refuses_hostile_bodies_as_render_error(tmp_path: Path, body: bytes) -> None:
    path = tmp_path / "log.json"
    path.write_bytes(body)

    with pytest.raises(RenderError, match="cannot read|not valid JSON|repeats a key"):
        load_render_log(path)


@pytest.mark.parametrize("field", ["total_cost_usd", "cost_usd"])
def test_load_refuses_cost_too_large_for_float(tmp_path: Path, field: str) -> None:
    def mutate(payload: dict[str, Any]) -> None:
        target = payload if field == "total_cost_usd" else payload["segments"][0]
        target[field] = 10**400

    with pytest.raises(RenderError, match="too large"):
        load_render_log(_broken(tmp_path, mutate))


def _padded(log: Any, count: int) -> Any:
    """Return ``log`` widened to ``count`` segments, so a torn write covers many bytes."""
    template = log.segments[0]
    segments = tuple(replace(template, index=position) for position in range(1, count + 1))
    return replace(log, segments=segments, total_audio_bytes=count * template.audio_bytes)


def test_save_publishes_by_rename_and_leaves_no_temp_file(tmp_path: Path) -> None:
    path = tmp_path / "ep002.json"
    destinations: list[Path] = []
    replace_file = os.replace

    def recording_replace(source: Any, destination: Any) -> None:
        destinations.append(Path(destination))
        replace_file(source, destination)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(os, "replace", recording_replace)
        save_render_log(path, _log(tmp_path))
    assert destinations == [path]
    assert not list(tmp_path.glob(f".{path.name}.*.tmp"))


def test_failed_save_keeps_the_previous_record_and_cleans_up(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "ep002.json"
    previous = _log(tmp_path)
    save_render_log(path, previous)
    before = path.read_bytes()

    def broken_replace(source: Any, destination: Any) -> None:
        raise OSError("no space left on device")

    monkeypatch.setattr(os, "replace", broken_replace)
    with pytest.raises(RenderError, match="cannot write render log"):
        save_render_log(path, replace(previous, retries=1))
    assert path.read_bytes() == before
    assert not list(tmp_path.glob(f".{path.name}.*.tmp"))


def test_save_syncs_the_whole_file_before_the_rename_and_the_directory_after(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "ep002.json"
    log = _log(tmp_path)
    events: list[tuple[str, int, int]] = []
    sync, replace_file = os.fsync, os.replace

    def recording_fsync(descriptor: int) -> None:
        status = os.fstat(descriptor)
        is_directory = stat.S_ISDIR(status.st_mode)
        size = 0 if is_directory else status.st_size
        events.append(("sync-dir" if is_directory else "sync-file", status.st_ino, size))
        sync(descriptor)

    def recording_replace(source: Any, destination: Any) -> None:
        events.append(("replace", 0, 0))
        replace_file(source, destination)

    monkeypatch.setattr(os, "fsync", recording_fsync)
    monkeypatch.setattr(os, "replace", recording_replace)
    save_render_log(path, log)

    # The size proves Python's buffer reached the kernel before the sync, not only at close.
    published = path.stat()
    expected = [("sync-file", published.st_ino, published.st_size), ("replace", 0, 0)]
    if os.name != "nt":
        expected.append(("sync-dir", tmp_path.stat().st_ino, 0))
    assert events == expected


@pytest.mark.parametrize(
    ("failure", "raised"),
    [(OSError("input/output error"), RenderError), (RuntimeError("interrupted"), RuntimeError)],
    ids=["os-error", "other-error"],
)
def test_failure_between_write_and_rename_keeps_the_previous_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: Exception, raised: type[Exception]
) -> None:
    path = tmp_path / "ep002.json"
    previous = _log(tmp_path)
    save_render_log(path, previous)
    before = path.read_bytes()
    descriptors: list[int] = []

    def broken_fsync(descriptor: int) -> None:
        descriptors.append(descriptor)
        raise failure

    with monkeypatch.context() as patch:
        patch.setattr(os, "fsync", broken_fsync)
        with pytest.raises(raised, match=str(failure)):
            save_render_log(path, replace(previous, retries=1))
    assert path.read_bytes() == before
    assert load_render_log(path) == previous
    assert not list(tmp_path.glob("*.tmp")) and not list(tmp_path.glob(".*.tmp"))
    assert len(descriptors) == 1
    with pytest.raises(OSError):
        os.fstat(descriptors[0])


@pytest.mark.skipif(os.name == "nt", reason="Windows cannot fsync a directory")
def test_failed_directory_sync_is_reported_with_the_new_record_whole(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "ep002.json"
    previous = _log(tmp_path)
    save_render_log(path, previous)
    updated = replace(previous, retries=1)
    sync = os.fsync

    def fsync_files_only(descriptor: int) -> None:
        if stat.S_ISDIR(os.fstat(descriptor).st_mode):
            raise OSError("input/output error")
        sync(descriptor)

    monkeypatch.setattr(os, "fsync", fsync_files_only)
    with pytest.raises(RenderError, match="not confirmed durable"):
        save_render_log(path, updated)
    assert load_render_log(path) == updated
    assert not list(tmp_path.glob(".*.tmp"))


def test_concurrent_writers_never_show_a_reader_a_partial_file(tmp_path: Path) -> None:
    path = tmp_path / "ep002.json"
    short = _padded(_log(tmp_path), 40)
    tall = _padded(_log(tmp_path), 400)
    save_render_log(path, short)
    start = threading.Barrier(3)
    refusals: list[str] = []
    reads: list[Path] = []

    def write(log: Any) -> None:
        start.wait()
        for _ in range(40):
            save_render_log(path, log)

    def read() -> None:
        start.wait()
        for _ in range(160):
            try:
                load_render_log(path)
            except RenderError as error:
                refusals.append(str(error))
            else:
                reads.append(path)

    threads = [
        threading.Thread(target=write, args=(short,)),
        threading.Thread(target=write, args=(tall,)),
        threading.Thread(target=read),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert refusals == []
    assert reads
    assert load_render_log(path) in (short, tall)
    assert not list(tmp_path.glob(f".{path.name}.*.tmp"))


def test_save_renames_past_a_transient_reader_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import src.tools.podcast.render_log_store as store

    path = tmp_path / "ep002.json"
    previous = _log(tmp_path)
    save_render_log(path, previous)
    updated = replace(previous, retries=1)
    real_replace = os.replace
    holds = {"remaining": 2}
    delays: list[float] = []
    monkeypatch.setattr(store.time, "sleep", delays.append)

    def locked_replace(source: Any, target: Any) -> None:
        if holds["remaining"]:
            holds["remaining"] -= 1
            raise PermissionError(13, "Access is denied", str(target))
        real_replace(source, target)

    monkeypatch.setattr(os, "replace", locked_replace)
    save_render_log(path, updated)
    assert load_render_log(path) == updated
    assert delays == [pytest.approx(store.LOCK_RETRY_BASE_SECONDS * 2**n) for n in (0, 1)]
    assert not list(tmp_path.glob(".*.tmp"))


def test_save_fails_closed_when_the_lock_never_clears(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import src.tools.podcast.render_log_store as store

    path = tmp_path / "ep002.json"
    previous = _log(tmp_path)
    save_render_log(path, previous)
    before = path.read_bytes()
    delays: list[float] = []
    monkeypatch.setattr(store.time, "sleep", delays.append)

    def always_locked(source: Any, target: Any) -> None:
        raise PermissionError(13, "Access is denied", str(target))

    monkeypatch.setattr(os, "replace", always_locked)
    with pytest.raises(RenderError, match="cannot write"):
        save_render_log(path, replace(previous, retries=1))
    assert path.read_bytes() == before
    assert len(delays) == store.LOCK_RETRY_ATTEMPTS - 1
    assert all(later > earlier for earlier, later in zip(delays, delays[1:], strict=False))
    assert not list(tmp_path.glob(".*.tmp"))


def test_load_retries_past_a_transient_writer_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import src.tools.podcast.render_log_store as store

    path = tmp_path / "ep002.json"
    log = _log(tmp_path)
    save_render_log(path, log)
    real_read_text = Path.read_text
    holds = {"remaining": 2}
    delays: list[float] = []
    monkeypatch.setattr(store.time, "sleep", delays.append)

    def locked_read_text(self: Path, *args: Any, **kwargs: Any) -> str:
        if self == path and holds["remaining"]:
            holds["remaining"] -= 1
            raise PermissionError(13, "Access is denied", str(self))
        return real_read_text(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", locked_read_text)
    assert load_render_log(path) == log
    assert len(delays) == 2


def test_load_fails_closed_when_the_lock_never_clears(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import src.tools.podcast.render_log_store as store

    path = tmp_path / "ep002.json"
    save_render_log(path, _log(tmp_path))
    delays: list[float] = []
    monkeypatch.setattr(store.time, "sleep", delays.append)

    def always_locked(self: Path, *args: Any, **kwargs: Any) -> str:
        raise PermissionError(13, "Access is denied", str(self))

    monkeypatch.setattr(Path, "read_text", always_locked)
    with pytest.raises(RenderError, match="cannot read"):
        load_render_log(path)
    assert len(delays) == store.LOCK_RETRY_ATTEMPTS - 1
