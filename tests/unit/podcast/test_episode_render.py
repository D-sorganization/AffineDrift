"""Tests for approval-gated podcast rendering and artifact verification (#6275)."""

from __future__ import annotations

import base64
import json
import math
from collections.abc import Callable
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
import requests
import yaml

from scripts.podcast import generate_episode
from src.tools.podcast import episode_render as er
from src.tools.podcast import gemini_tts
from src.tools.podcast.allowlist import SourceAllowlist
from src.tools.podcast.episode_script import load_script, render_review
from src.tools.podcast.render_log_store import write_atomic_bytes
from src.tools.podcast.source_passages import bind_passages
from src.tools.podcast.tts_render import RenderError, SynthesisOutcome, TransientSynthesisError

pytestmark = pytest.mark.unit
SITE = "/articles/putting-roll-models.html"
PUBLIC = SourceAllowlist(frozenset({SITE}), frozenset(), frozenset(), ())
VOICES = {"host_a": "voice-a", "host_b": "voice-b"}
CLAIM = "Eleven private putting models collapsed into one core."
ALLOW_YAML = f"site_paths: [{SITE}]\nrepo_revisions: []\nrepo_files: []\nrepo_directories: []\n"
SCRIPT_DOC = {
    "lesson_id": "ep002-shaft-rebound",
    "title": "When the Shaft Rebounds",
    "learning_objective": "Explain how a rebounding shaft changes loft.",
    "recall_question": "Which two quantities decide delivered loft?",
    "pronunciation_cues": [{"written": "ZTCF", "spoken": "zee tee see eff"}],
    "claims": [
        {"ref": "c1", "text": CLAIM, "source": f"https://affinedrift.com{SITE}", "passage": CLAIM}
    ],
    "turns": [
        {"speaker": "host_a", "text": "Welcome. Name ZTCF first.", "claims": ["c1"]},
        {"speaker": "host_b", "text": "Speed loads the shaft.", "claims": []},
    ],
}


def _setup(root: Path, *, approve: bool = True) -> tuple[er.BoundEpisode, Path, er.RenderTargets]:
    (root / "articles").mkdir(parents=True, exist_ok=True)
    (root / "articles/putting-roll-models.qmd").write_text(f"{CLAIM}\n", encoding="utf-8")
    sp = root / "ep002.yaml"
    sp.write_text(yaml.safe_dump(SCRIPT_DOC), encoding="utf-8")
    (root / "allowlist.yaml").write_text(ALLOW_YAML, encoding="utf-8")
    script = load_script(sp, PUBLIC)
    ep = er.BoundEpisode(script=script, bindings=bind_passages(script, root))
    t = er.RenderTargets(root / "rev/ep002.md", root / "aud/ep002.mp3", root / "log/ep002.json")
    if approve:
        t.review_path.parent.mkdir(parents=True, exist_ok=True)
        t.review_path.write_text(render_review(script, ep.bindings), encoding="utf-8")
    return ep, sp, t


class FakeSynth:
    def __init__(self, *, fail_on: int | None = None, transient_once: bool = False) -> None:
        self.calls: list[tuple[str, str, str]] = []
        self._fail_on, self._transient = fail_on, transient_once

    def synthesize(self, *, voice_id: str, speaker: str, spoken_text: str) -> SynthesisOutcome:
        self.calls.append((voice_id, speaker, spoken_text))
        if self._transient and len(self.calls) == 1:
            self._transient = False
            raise TransientSynthesisError("rate limit")
        if self._fail_on == len(self.calls):
            raise RuntimeError("provider down")
        return SynthesisOutcome(audio=f"MP3:{voice_id}:{len(self.calls)}".encode(), cost_usd=0.25)


def test_render_approved_episode_writes_audio_log_and_verifies(tmp_path: Path) -> None:
    ep, _, t = _setup(tmp_path)
    res = er.render_approved_episode(
        ep, FakeSynth(transient_once=True), t, er.RenderOptions(VOICES)
    )
    assert t.audio_path.read_bytes() == res.audio and res.log.retries == 1
    assert er.verify_rendered_episode(ep, t, VOICES) == res.log


@pytest.mark.parametrize(("content", "match"), [(None, "missing"), ("# Stale\n", "stale")])
def test_render_refuses_unapproved_review(tmp_path: Path, content: str | None, match: str) -> None:
    ep, _, t = _setup(tmp_path, approve=False)
    if content is not None:
        t.review_path.parent.mkdir(parents=True, exist_ok=True)
        t.review_path.write_text(content, encoding="utf-8")
    synth = FakeSynth()
    with pytest.raises(RenderError, match=match):
        er.render_approved_episode(ep, synth, t, er.RenderOptions(VOICES))
    assert synth.calls == [] and not t.audio_path.exists() and not t.log_path.exists()


def test_mid_episode_failure_writes_nothing_and_keeps_completed(tmp_path: Path) -> None:
    ep, _, t = _setup(tmp_path)
    with pytest.raises(RenderError, match="RuntimeError") as info:
        er.render_approved_episode(ep, FakeSynth(fail_on=2), t, er.RenderOptions(VOICES))
    assert len(info.value.completed) == 1 and not t.audio_path.exists() and not t.log_path.exists()


def test_verify_refuses_tampered_audio_forged_logs_and_review_drift(tmp_path: Path) -> None:
    audio_tampers: list[Callable[[Path], Any]] = [
        lambda p: p.write_bytes(p.read_bytes()[:-1]),
        lambda p: p.write_bytes(p.read_bytes() + b"\x00"),
        lambda p: p.write_bytes(b""),
        lambda p: p.unlink(),
        lambda p: (p.unlink(), p.mkdir()),
    ]
    for idx, tamper in enumerate(audio_tampers):
        ep, _, t = _setup(tmp_path / f"a{idx}")
        er.render_approved_episode(ep, FakeSynth(), t, er.RenderOptions(VOICES))
        tamper(t.audio_path)
        with pytest.raises(RenderError, match="audio"):
            er.verify_rendered_episode(ep, t, VOICES)
    log_mutators: list[Callable[[dict[str, Any]], None]] = [
        lambda d: d.__setitem__("total_cost_usd", 0.0),
        lambda d: d.__setitem__("total_audio_bytes", d["total_audio_bytes"] + 1),
        lambda d: d["segments"][0].__setitem__("voice_id", "wrong-voice"),
        lambda d: d["segments"][0].__setitem__("spoken_text", "forged"),
        lambda d: d.__setitem__("lesson_id", "ep999-forged"),
        lambda d: d.__setitem__("retries", True),
        lambda d: d.__setitem__("total_cost_usd", math.nan),
    ]
    for idx, mutate in enumerate(log_mutators):
        ep, _, t = _setup(tmp_path / f"l{idx}")
        er.render_approved_episode(ep, FakeSynth(), t, er.RenderOptions(VOICES))
        payload = json.loads(t.log_path.read_text(encoding="utf-8"))
        mutate(payload)
        t.log_path.write_text(json.dumps(payload, allow_nan=True), encoding="utf-8")
        with pytest.raises(RenderError):
            er.verify_rendered_episode(ep, t, VOICES)
    ep, _, t = _setup(tmp_path / "drift")
    er.render_approved_episode(ep, FakeSynth(), t, er.RenderOptions(VOICES))
    t.review_path.write_text("edited after render\n", encoding="utf-8")
    with pytest.raises(RenderError, match="stale"):
        er.verify_rendered_episode(ep, t, VOICES)


def test_contract_guards_reject_bad_inputs(tmp_path: Path) -> None:
    ep, _, t = _setup(tmp_path)
    same = tmp_path / "same"
    bad_r: tuple[Any, ...] = (True, False, -1, 6, 1.5, math.nan, math.inf, "2")
    bad_v: tuple[Any, ...] = ({}, {"host_a": "", "host_b": "b"}, {"host_a": True, "host_b": "b"})
    cases: list[tuple[Callable[[], Any], str]] = [
        *((lambda b=x: er.RenderOptions(VOICES, max_retries=b), "max_retries") for x in bad_r),
        *((lambda v=x: er.RenderOptions(v), "voices") for x in bad_v),
        (lambda: er.RenderTargets("a.md", same, tmp_path / "b.json"), "Path"),  # type: ignore[arg-type]
        (lambda: er.RenderTargets(tmp_path / "a.md", same, same), "distinct"),
        (lambda: er.BoundEpisode("bad", ep.bindings), "EpisodeScript"),  # type: ignore[arg-type]
        (lambda: er.BoundEpisode(ep.script, ()), "bindings"),
        (lambda: er.require_approved_review("bad", t.review_path), "BoundEpisode"),  # type: ignore[arg-type]
        (lambda: er.render_approved_episode(ep, object(), t, er.RenderOptions(VOICES)), "synthesizer"),  # type: ignore[arg-type]
        (lambda: er.verify_rendered_episode(ep, "bad", VOICES), "RenderTargets"),  # type: ignore[arg-type]
        (lambda: write_atomic_bytes("bad", b"x"), "Path"),  # type: ignore[arg-type]
        (lambda: write_atomic_bytes(same, "x"), "bytes"),  # type: ignore[arg-type]
    ]
    for call, match in cases:
        with pytest.raises(RenderError, match=match):
            call()


def test_cli_render_verify_and_fail_closed_gates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _, sp, t = _setup(tmp_path, approve=False)
    monkeypatch.setattr(generate_episode, "ROOT", tmp_path)
    for variable in gemini_tts.GEMINI_ENV_VARS:
        monkeypatch.delenv(variable, raising=False)
    base = [str(sp), f"--allowlist={tmp_path / 'allowlist.yaml'}", f"--output={t.review_path}"]
    flags = [
        *base,
        f"--audio-output={t.audio_path}",
        f"--log-output={t.log_path}",
        "--host-a-voice=va",
        "--host-b-voice=vb",
    ]
    assert generate_episode.main([*base, "--render"], synthesizer=FakeSynth()) == 1
    assert "voice" in capsys.readouterr().err.lower()
    synth = FakeSynth()
    assert generate_episode.main([*flags, "--render"], synthesizer=synth) == 1 and synth.calls == []
    assert generate_episode.main(base) == 0
    assert generate_episode.main([*flags, "--render"]) == 1
    assert "synthesizer" in capsys.readouterr().err.lower() and not t.audio_path.exists()
    assert generate_episode.main([*flags, "--render"], synthesizer=FakeSynth()) == 0
    assert generate_episode.main([*flags, "--verify-render"]) == 0
    t.audio_path.write_bytes(t.audio_path.read_bytes()[:-1])
    assert generate_episode.main([*flags, "--verify-render"]) == 1
    assert "audio" in capsys.readouterr().err.lower()


def _render_flags(sp: Path, t: er.RenderTargets, root: Path, host_b_voice: str) -> list[str]:
    return [
        str(sp),
        f"--allowlist={root / 'allowlist.yaml'}",
        f"--output={t.review_path}",
        f"--audio-output={t.audio_path}",
        f"--log-output={t.log_path}",
        "--host-a-voice=va",
        f"--host-b-voice={host_b_voice}",
    ]


def test_cli_refuses_one_voice_for_both_hosts_without_spending(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The render CLI is where an operator types the voices, so it must fail before any call.

    #6275 deliverable 1 asks for multi-speaker TTS; passing one voice twice would otherwise pay
    the provider for an episode whose two hosts are indistinguishable on air.
    """
    _, sp, t = _setup(tmp_path, approve=False)
    monkeypatch.setattr(generate_episode, "ROOT", tmp_path)
    for variable in gemini_tts.GEMINI_ENV_VARS:
        monkeypatch.delenv(variable, raising=False)
    synth = FakeSynth()
    assert (
        generate_episode.main(
            [*_render_flags(sp, t, tmp_path, "va"), "--render"], synthesizer=synth
        )
        == 1
    )
    assert synth.calls == [] and "distinct" in capsys.readouterr().err.lower()
    assert not t.audio_path.exists() and not t.log_path.exists()


def test_cli_verify_render_refuses_a_collapsed_voice_mapping(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _, sp, t = _setup(tmp_path)
    monkeypatch.setattr(generate_episode, "ROOT", tmp_path)
    for variable in gemini_tts.GEMINI_ENV_VARS:
        monkeypatch.delenv(variable, raising=False)
    assert (
        generate_episode.main(
            [*_render_flags(sp, t, tmp_path, "vb"), "--render"], synthesizer=FakeSynth()
        )
        == 0
    )
    assert generate_episode.main([*_render_flags(sp, t, tmp_path, "va"), "--verify-render"]) == 1
    assert "distinct" in capsys.readouterr().err.lower()


GEMINI_ENV = {
    "GEMINI_API_KEY": "cli-test-gemini-key-value",
    "GEMINI_TTS_MODEL": "gemini-2.5-flash-preview-tts",
    "GEMINI_TTS_INPUT_USD_PER_MTOKEN": "0.50",
    "GEMINI_TTS_OUTPUT_USD_PER_MTOKEN": "10.00",
}
MP3_SYNC = b"\xff\xfb\x90\x00"


class FakeGeminiHttp(requests.Session):
    """Speak each turn in real PCM audio/L16 bytes with input and output token usage."""

    def __init__(self, chunks: tuple[bytes, ...]) -> None:
        super().__init__()
        self.chunks, self.calls = list(chunks), []

    def post(self, url: str, **kwargs: Any) -> requests.Response:
        self.calls.append({"url": url, **kwargs})
        part = {
            "inlineData": {
                "mimeType": "audio/L16;codec=pcm;rate=24000",
                "data": base64.b64encode(self.chunks.pop(0)).decode("ascii"),
            }
        }
        usage = {"promptTokenCount": 1000, "candidatesTokenCount": 5000, "totalTokenCount": 6000}
        payload = {
            "candidates": [{"content": {"parts": [part]}, "finishReason": "STOP"}],
            "usageMetadata": usage,
        }
        answer = requests.Response()
        answer.status_code = 200
        answer._content = json.dumps(payload).encode("utf-8")
        answer.raw = BytesIO()
        return answer


class FakeCliTranscoder:
    """Deterministic MP3 encoder seam for CLI rendering tests."""

    def encode_mp3(self, pcm: Any) -> bytes:
        return MP3_SYNC + pcm.pcm_bytes


def _gemini_cli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[list[str], er.RenderTargets]:
    _, sp, t = _setup(tmp_path)
    monkeypatch.setattr(generate_episode, "ROOT", tmp_path)
    for variable, value in GEMINI_ENV.items():
        monkeypatch.setenv(variable, value)
    flags = [
        str(sp),
        f"--allowlist={tmp_path / 'allowlist.yaml'}",
        f"--output={t.review_path}",
        f"--audio-output={t.audio_path}",
        f"--log-output={t.log_path}",
        "--host-a-voice=Kore",
        "--host-b-voice=Puck",
    ]
    return flags, t


def test_cli_render_binds_the_gemini_provider_from_the_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No synthesizer is injected: the CLI must reach for the configured Gemini provider."""
    args, t = _gemini_cli(tmp_path / "render", monkeypatch)
    http = FakeGeminiHttp((b"\x01\x00\x02\x00", b"\x03\x00\x04\x00"))
    monkeypatch.setattr(gemini_tts, "_new_session", lambda: http)
    monkeypatch.setattr(gemini_tts, "_new_transcoder", lambda: FakeCliTranscoder())
    assert generate_episode.main([*args, "--render"]) == 0
    assert (
        t.audio_path.read_bytes() == MP3_SYNC + b"\x01\x00\x02\x00" + MP3_SYNC + b"\x03\x00\x04\x00"
    )
    assert len(http.calls) == 2
    voices = [
        c["json"]["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]
        for c in http.calls
    ]
    assert voices == [{"voiceName": "Kore"}, {"voiceName": "Puck"}]
    assert all(GEMINI_ENV["GEMINI_API_KEY"] not in c["url"] for c in http.calls)
    logged = json.loads(t.log_path.read_text(encoding="utf-8"))
    expected_total = 2 * ((1000 * 0.50 + 5000 * 10.00) / 1_000_000)
    assert logged["total_cost_usd"] == pytest.approx(expected_total)
    assert generate_episode.main([*args, "--verify-render"]) == 0


def test_cli_render_refuses_a_half_configured_environment_without_spending(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    args, t = _gemini_cli(tmp_path / "half", monkeypatch)
    monkeypatch.delenv("GEMINI_TTS_MODEL")
    opened: list[str] = []
    monkeypatch.setattr(gemini_tts, "_new_session", lambda: opened.append("session"))
    assert generate_episode.main([*args, "--render"]) == 1
    assert not t.audio_path.exists() and not t.log_path.exists() and opened == []
    printed = capsys.readouterr().err
    assert "GEMINI_TTS_MODEL" in printed and GEMINI_ENV["GEMINI_API_KEY"] not in printed
