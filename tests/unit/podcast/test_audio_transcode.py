"""Tests for Gemini TTS PCM/WAV decoding and MP3 transcoding seam (#6275, deliverable 1)."""

from __future__ import annotations

import math
import subprocess
import sys
import types
import wave
from io import BytesIO
from typing import Any

import pytest

from src.tools.podcast import audio_transcode as at
from src.tools.podcast.audio_transcode import (
    AudioFormat,
    AudioTranscodeError,
    FfmpegMp3Transcoder,
    PcmAudio,
    decode_gemini_audio,
    is_valid_mp3_bytes,
    resolve_ffmpeg_executable,
)

pytestmark = pytest.mark.unit

MP3_FRAME = b"\xff\xfb\x90\x00" + b"\x00" * 32
PCM_MONO_24K = b"\x01\x00\x02\x00\xff\x7f\x00\x80"


def make_wav(
    frames: bytes = PCM_MONO_24K,
    *,
    rate: int = 24_000,
    channels: int = 1,
    sampwidth: int = 2,
) -> bytes:
    """Build a valid uncompressed WAV payload in memory."""
    buf = BytesIO()
    with wave.open(buf, "wb") as writer:
        writer.setnchannels(channels)
        writer.setsampwidth(sampwidth)
        writer.setframerate(rate)
        writer.writeframes(frames)
    return buf.getvalue()


def test_audio_format_and_pcm_audio_validate_contracts() -> None:
    fmt = AudioFormat(sample_rate_hz=24_000, channels=1, sample_width_bytes=2)
    pcm = PcmAudio(pcm_bytes=PCM_MONO_24K, fmt=fmt)
    assert pcm.fmt.frame_bytes == 2

    for bad_rate in (True, False, 0, -24_000, 7_999, 192_001, 24_000.5, "24000"):
        with pytest.raises(AudioTranscodeError, match="sample_rate_hz"):
            AudioFormat(sample_rate_hz=bad_rate)  # type: ignore[arg-type]
    for bad_ch in (True, 0, 3, -1, 1.0, "1"):
        with pytest.raises(AudioTranscodeError, match="channels"):
            AudioFormat(sample_rate_hz=24_000, channels=bad_ch)  # type: ignore[arg-type]
    for bad_width in (True, 1, 2.0, 3, 4, "2"):
        with pytest.raises(AudioTranscodeError, match="sample_width_bytes"):
            AudioFormat(sample_rate_hz=24_000, sample_width_bytes=bad_width)  # type: ignore[arg-type]
    for bad_bytes in (b"", "raw", b"\x01\x02\x03"):
        with pytest.raises(AudioTranscodeError, match="pcm_bytes"):
            PcmAudio(pcm_bytes=bad_bytes, fmt=fmt)  # type: ignore[arg-type]
    with pytest.raises(AudioTranscodeError, match="AudioFormat"):
        PcmAudio(pcm_bytes=PCM_MONO_24K, fmt="bad")  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("mime", "payload", "expected_rate", "expected_channels"),
    [
        ("audio/L16;codec=pcm;rate=24000", PCM_MONO_24K, 24_000, 1),
        ("audio/l16; rate=16000", PCM_MONO_24K, 16_000, 1),
        ("audio/L16;codec=pcm;rate=24000;channels=2", PCM_MONO_24K, 24_000, 2),
        ('audio/L16; codec="pcm"; rate="24000"', PCM_MONO_24K, 24_000, 1),
    ],
)
def test_decode_gemini_audio_parses_l16_pcm_replies(
    mime: str, payload: bytes, expected_rate: int, expected_channels: int
) -> None:
    pcm = decode_gemini_audio(payload, mime)
    assert pcm.pcm_bytes == payload
    assert pcm.fmt == AudioFormat(sample_rate_hz=expected_rate, channels=expected_channels)


@pytest.mark.parametrize(
    "mime", ["audio/wav", "audio/x-wav", "audio/wave", "AUDIO/WAV; charset=bin"]
)
def test_decode_gemini_audio_parses_wav_replies(mime: str) -> None:
    wav_bytes = make_wav(PCM_MONO_24K, rate=24_000, channels=1)
    pcm = decode_gemini_audio(wav_bytes, mime)
    assert pcm.pcm_bytes == PCM_MONO_24K
    assert pcm.fmt == AudioFormat(sample_rate_hz=24_000, channels=1)


@pytest.mark.parametrize(
    ("payload", "mime", "match"),
    [
        (b"", "audio/L16;rate=24000", "non-empty"),
        (PCM_MONO_24K, "", "mimeType"),
        (PCM_MONO_24K, "audio/mpeg", "unsupported"),
        (PCM_MONO_24K, "audio/mulaw;rate=8000", "unsupported"),
        (PCM_MONO_24K, "application/json", "unsupported"),
        (PCM_MONO_24K, "audio/L16", "rate"),
        (PCM_MONO_24K, "audio/L16;rate=abc", "rate"),
        (PCM_MONO_24K, "audio/L16;rate=0", "rate"),
        (PCM_MONO_24K, "audio/L16;rate=4000", "sample_rate_hz"),
        (PCM_MONO_24K, "audio/L16;codec=mulaw;rate=24000", "codec"),
        (PCM_MONO_24K, "audio/L16;rate=24000;channels=3", "channels"),
        (PCM_MONO_24K, "audio/L16;rate=24000;rate=16000", "duplicate"),
        (PCM_MONO_24K, "audio/L16;malformed", "parameter"),
        (b"\x01\x02\x03", "audio/L16;rate=24000", "pcm_bytes"),
        (b"not a wav file", "audio/wav", "WAV"),
        (make_wav(b"", rate=24_000), "audio/wav", "empty"),
        (make_wav(b"\x01\x02\x03\x04", rate=24_000, sampwidth=1), "audio/wav", "16-bit"),
        (make_wav(PCM_MONO_24K, rate=24_000)[:-2], "audio/wav", "truncated"),
    ],
)
def test_decode_gemini_audio_refuses_malformed_or_unsupported_audio(
    payload: bytes, mime: str, match: str
) -> None:
    with pytest.raises(AudioTranscodeError, match=match):
        decode_gemini_audio(payload, mime)


def test_is_valid_mp3_bytes_checks_frame_sync_or_id3() -> None:
    assert is_valid_mp3_bytes(MP3_FRAME) is True
    assert is_valid_mp3_bytes(b"ID3\x04\x00\x00\x00") is True
    for bad in (b"", b"abc", b"\x00\x00\x00\x00", b"RIFF1234", "mp3"):
        assert is_valid_mp3_bytes(bad) is False


def test_ffmpeg_transcoder_builds_deterministic_command_and_encodes() -> None:
    seen: list[dict[str, Any]] = []

    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        seen.append({"cmd": cmd, **kwargs})
        return subprocess.CompletedProcess(cmd, 0, stdout=MP3_FRAME, stderr=b"")

    transcoder = FfmpegMp3Transcoder(
        ffmpeg_exe="/usr/bin/ffmpeg", bitrate_kbps=128, timeout_seconds=45.0, runner=fake_run
    )
    pcm = PcmAudio(PCM_MONO_24K, AudioFormat(24_000, channels=1))
    out = transcoder.encode_mp3(pcm)
    assert out == MP3_FRAME
    [call] = seen
    assert call["cmd"] == [
        "/usr/bin/ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "s16le",
        "-ar",
        "24000",
        "-ac",
        "1",
        "-i",
        "pipe:0",
        "-map_metadata",
        "-1",
        "-id3v2_version",
        "0",
        "-write_xing",
        "0",
        "-c:a",
        "libmp3lame",
        "-b:a",
        "128k",
        "-f",
        "mp3",
        "pipe:1",
    ]
    assert call["input"] == PCM_MONO_24K and call["timeout"] == 45.0 and call["check"] is False


def test_ffmpeg_transcoder_refuses_bad_config_and_encoder_failures() -> None:
    for bad_exe in ("", "   ", "ffmpeg\n-i"):
        with pytest.raises(AudioTranscodeError, match="ffmpeg_exe"):
            FfmpegMp3Transcoder(ffmpeg_exe=bad_exe)
    for bad_kbps in (True, 16, 512, 128.0, "128"):
        with pytest.raises(AudioTranscodeError, match="bitrate_kbps"):
            FfmpegMp3Transcoder(ffmpeg_exe="ffmpeg", bitrate_kbps=bad_kbps)  # type: ignore[arg-type]
    for bad_t in (True, 0, -1.0, math.nan, math.inf, "30"):
        with pytest.raises(AudioTranscodeError, match="timeout_seconds"):
            FfmpegMp3Transcoder(ffmpeg_exe="ffmpeg", timeout_seconds=bad_t)  # type: ignore[arg-type]
    with pytest.raises(AudioTranscodeError, match="runner"):
        FfmpegMp3Transcoder(ffmpeg_exe="ffmpeg", runner="nope")  # type: ignore[arg-type]

    pcm = PcmAudio(PCM_MONO_24K, AudioFormat(24_000))
    with pytest.raises(AudioTranscodeError, match="PcmAudio"):
        FfmpegMp3Transcoder(ffmpeg_exe="ffmpeg").encode_mp3("bad")  # type: ignore[arg-type]

    def fail_rc(cmd: list[str], **_kw: Any) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(cmd, 1, stdout=b"", stderr=b"encode error")

    def bad_out(cmd: list[str], **_kw: Any) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(cmd, 0, stdout=b"not-mp3", stderr=b"")

    def tagged_out(cmd: list[str], **_kw: Any) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(
            cmd, 0, stdout=b"ID3\x04\x00TSSELavc" + MP3_FRAME, stderr=b""
        )

    def boom(cmd: list[str], **_kw: Any) -> subprocess.CompletedProcess[bytes]:
        raise subprocess.TimeoutExpired(cmd, 5.0)

    def missing(_cmd: list[str], **_kw: Any) -> subprocess.CompletedProcess[bytes]:
        raise FileNotFoundError("no ffmpeg")

    for runner, match in [
        (fail_rc, "exited with code 1"),
        (bad_out, "invalid or empty MP3"),
        (tagged_out, "ID3v2 tag"),
        (boom, "timed out"),
        (missing, "failed to launch"),
    ]:
        with pytest.raises(AudioTranscodeError, match=match):
            FfmpegMp3Transcoder(ffmpeg_exe="ffmpeg", runner=runner).encode_mp3(pcm)


def test_resolve_ffmpeg_executable_checks_path_then_imageio_then_refuses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(at.shutil, "which", lambda _name: "/opt/bin/ffmpeg")
    assert resolve_ffmpeg_executable() == "/opt/bin/ffmpeg"

    monkeypatch.setattr(at.shutil, "which", lambda _name: None)
    fake_mod = types.ModuleType("imageio_ffmpeg")
    fake_mod.get_ffmpeg_exe = lambda: "/bundle/ffmpeg"  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "imageio_ffmpeg", fake_mod)
    assert resolve_ffmpeg_executable() == "/bundle/ffmpeg"

    monkeypatch.setitem(sys.modules, "imageio_ffmpeg", None)
    with pytest.raises(AudioTranscodeError, match="ffmpeg"):
        resolve_ffmpeg_executable()
