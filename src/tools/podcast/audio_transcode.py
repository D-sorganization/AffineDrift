"""Decode Gemini TTS PCM/WAV replies and transcode them to publishable MP3 (#6275).

Gemini speech-generation endpoints emit uncompressed 16-bit little-endian linear PCM
(``audio/L16;codec=pcm;rate=24000`` on preview models) or WAV containers (``audio/wav``),
never MP3. This module validates and decodes those reply formats into ``PcmAudio`` and
encodes them to raw CBR MP3 frames behind the :class:`Mp3Transcoder` seam so consecutive
turns concatenate cleanly and match the byte length recorded in ``RenderLog``.
"""

from __future__ import annotations

import importlib
import math
import re
import shutil
import subprocess
import wave
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from io import BytesIO
from typing import Any, Protocol

from src.tools.podcast.tts_render import RenderError

DEFAULT_PCM_CHANNELS = 1
PCM_SAMPLE_WIDTH_BYTES = 2
MIN_SAMPLE_RATE_HZ = 8_000
MAX_SAMPLE_RATE_HZ = 192_000
SUPPORTED_CHANNELS = (1, 2)
DEFAULT_MP3_BITRATE_KBPS = 128
MIN_MP3_BITRATE_KBPS = 32
MAX_MP3_BITRATE_KBPS = 320
DEFAULT_TRANSCODE_TIMEOUT_SECONDS = 60.0
_PCM_MIME_TYPES = frozenset({"audio/l16"})
_WAV_MIME_TYPES = frozenset({"audio/wav", "audio/x-wav", "audio/wave"})
_POSITIVE_DIGITS = re.compile(r"^[1-9][0-9]*$")
_MP3_ID3_PREFIX = b"ID3"
_MP3_SYNC_MASK = 0xE0
_MIN_MP3_BYTES = 4


class AudioTranscodeError(RenderError):
    """Raised when provider audio cannot be decoded or transcoded to valid MP3."""


def _require_int_in_range(value: object, name: str, lo: int, hi: int) -> int:
    """Return ``value`` as an int in ``[lo, hi]``, rejecting bool and non-integers."""
    if isinstance(value, bool) or not isinstance(value, int) or not lo <= value <= hi:
        raise AudioTranscodeError(f"{name} must be an integer in [{lo}, {hi}], got {value!r}")
    return value


def _require_positive_float(value: object, name: str) -> float:
    """Return ``value`` as a finite positive float, rejecting bool and non-numbers."""
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(float(value))
        or float(value) <= 0
    ):
        raise AudioTranscodeError(f"{name} must be a finite positive number, got {value!r}")
    return float(value)


@dataclass(frozen=True)
class AudioFormat:
    """Validated parameters for 16-bit signed little-endian linear PCM audio."""

    sample_rate_hz: int
    channels: int = DEFAULT_PCM_CHANNELS
    sample_width_bytes: int = PCM_SAMPLE_WIDTH_BYTES

    def __post_init__(self) -> None:
        """Refuse unsupported sample rates, channel counts, or sample widths."""
        _require_int_in_range(
            self.sample_rate_hz, "sample_rate_hz", MIN_SAMPLE_RATE_HZ, MAX_SAMPLE_RATE_HZ
        )
        if (
            isinstance(self.channels, bool)
            or not isinstance(self.channels, int)
            or self.channels not in SUPPORTED_CHANNELS
        ):
            raise AudioTranscodeError(
                f"channels must be one of {SUPPORTED_CHANNELS}, got {self.channels!r}"
            )
        if (
            isinstance(self.sample_width_bytes, bool)
            or not isinstance(self.sample_width_bytes, int)
            or self.sample_width_bytes != PCM_SAMPLE_WIDTH_BYTES
        ):
            raise AudioTranscodeError(
                f"sample_width_bytes must be {PCM_SAMPLE_WIDTH_BYTES} (16-bit PCM), "
                f"got {self.sample_width_bytes!r}"
            )

    @property
    def frame_bytes(self) -> int:
        """Number of bytes per interleaved PCM frame."""
        return self.channels * self.sample_width_bytes


@dataclass(frozen=True)
class PcmAudio:
    """Validated 16-bit signed little-endian PCM payload paired with its audio format."""

    pcm_bytes: bytes
    fmt: AudioFormat

    def __post_init__(self) -> None:
        """Refuse non-format, empty bytes, or payloads misaligned to whole PCM frames."""
        if not isinstance(self.fmt, AudioFormat):
            raise AudioTranscodeError(f"fmt must be an AudioFormat, got {self.fmt!r}")
        if not isinstance(self.pcm_bytes, bytes) or not self.pcm_bytes:
            raise AudioTranscodeError("pcm_bytes must be non-empty bytes")
        if len(self.pcm_bytes) % self.fmt.frame_bytes != 0:
            raise AudioTranscodeError(
                f"pcm_bytes length ({len(self.pcm_bytes)}) is not a multiple of "
                f"frame size ({self.fmt.frame_bytes})"
            )


def _strip_quotes(raw: str) -> str:
    """Remove one matching pair of surrounding double quotes if present."""
    if len(raw) >= 2 and raw[0] == '"' and raw[-1] == '"':
        return raw[1:-1]
    return raw


def _parse_mime_type(mime_type: object) -> tuple[str, dict[str, str]]:
    """Return lowercased media type and parameter mapping, refusing malformed headers."""
    if not isinstance(mime_type, str) or not mime_type.strip():
        raise AudioTranscodeError(f"mimeType must be a non-empty string, got {mime_type!r}")
    parts = [part.strip() for part in mime_type.split(";")]
    media_type = parts[0].lower()
    if not media_type:
        raise AudioTranscodeError(f"mimeType is missing a media type: {mime_type!r}")
    params: dict[str, str] = {}
    for token in parts[1:]:
        if not token:
            continue
        if "=" not in token:
            raise AudioTranscodeError(f"malformed mimeType parameter {token!r} in {mime_type!r}")
        key, value = token.split("=", 1)
        clean_key = key.strip().lower()
        if not clean_key or clean_key in params:
            raise AudioTranscodeError(f"duplicate or empty mimeType parameter {key!r}")
        params[clean_key] = _strip_quotes(value.strip())
    return media_type, params


def _parse_positive_param(params: Mapping[str, str], name: str) -> int:
    """Parse a positive base-10 integer parameter from a MIME parameter map."""
    raw = params.get(name, "")
    if _POSITIVE_DIGITS.fullmatch(raw) is None:
        raise AudioTranscodeError(f"audio/L16 parameter {name!r} must be a positive integer")
    return int(raw)


def _decode_l16(audio: bytes, params: Mapping[str, str]) -> PcmAudio:
    """Validate raw 16-bit little-endian PCM returned as ``audio/L16``."""
    codec = params.get("codec")
    if codec is not None and codec.lower() != "pcm":
        raise AudioTranscodeError(f"unsupported audio/L16 codec {codec!r}; expected 'pcm'")
    rate = _parse_positive_param(params, "rate")
    channels = (
        _parse_positive_param(params, "channels") if "channels" in params else DEFAULT_PCM_CHANNELS
    )
    return PcmAudio(pcm_bytes=audio, fmt=AudioFormat(sample_rate_hz=rate, channels=channels))


def _decode_wav(audio: bytes) -> PcmAudio:
    """Decode an uncompressed 16-bit PCM WAV container using the standard library."""
    try:
        with wave.open(BytesIO(audio), "rb") as reader:
            comp = reader.getcomptype()
            channels = reader.getnchannels()
            sampwidth = reader.getsampwidth()
            rate = reader.getframerate()
            nframes = reader.getnframes()
            frames = reader.readframes(nframes)
    except (wave.Error, EOFError, OSError) as error:
        raise AudioTranscodeError(f"invalid WAV payload: {type(error).__name__}") from None
    if comp != "NONE":
        raise AudioTranscodeError(f"unsupported compressed WAV format {comp!r}")
    if sampwidth != PCM_SAMPLE_WIDTH_BYTES:
        raise AudioTranscodeError(f"WAV must be 16-bit PCM, got {sampwidth * 8}-bit")
    if nframes <= 0 or not frames:
        raise AudioTranscodeError("WAV payload contains empty audio frames")
    expected_bytes = nframes * channels * sampwidth
    if len(frames) != expected_bytes:
        raise AudioTranscodeError(
            f"WAV payload is truncated: expected {expected_bytes} bytes, got {len(frames)}"
        )
    return PcmAudio(
        pcm_bytes=frames,
        fmt=AudioFormat(sample_rate_hz=rate, channels=channels, sample_width_bytes=sampwidth),
    )


def decode_gemini_audio(audio: bytes, mime_type: str) -> PcmAudio:
    """Decode a Gemini TTS ``audio/L16`` or ``audio/wav`` reply into validated PCM."""
    if not isinstance(audio, bytes) or not audio:
        raise AudioTranscodeError("audio payload must be non-empty bytes")
    media_type, params = _parse_mime_type(mime_type)
    if media_type in _PCM_MIME_TYPES:
        return _decode_l16(audio, params)
    if media_type in _WAV_MIME_TYPES:
        return _decode_wav(audio)
    raise AudioTranscodeError(
        f"unsupported Gemini TTS audio mimeType {mime_type!r}; expected audio/L16 or audio/wav"
    )


def is_valid_mp3_bytes(data: object) -> bool:
    """Return ``True`` when ``data`` starts with an MPEG audio frame sync or ID3v2 header."""
    if not isinstance(data, bytes) or len(data) < _MIN_MP3_BYTES:
        return False
    return data.startswith(_MP3_ID3_PREFIX) or (
        data[0] == 0xFF and (data[1] & _MP3_SYNC_MASK) == _MP3_SYNC_MASK
    )


class Mp3Transcoder(Protocol):
    """Seam that encodes validated 16-bit PCM audio into publishable MP3 bytes."""

    def encode_mp3(self, pcm: PcmAudio) -> bytes:
        """Encode ``pcm`` to valid MP3 bytes or raise :class:`AudioTranscodeError`."""
        ...


def resolve_ffmpeg_executable() -> str:
    """Return a usable ``ffmpeg`` executable from PATH or ``imageio-ffmpeg``."""
    on_path = shutil.which("ffmpeg")
    if on_path:
        return on_path
    try:
        module: Any = importlib.import_module("imageio_ffmpeg")
        bundled = module.get_ffmpeg_exe()
    except (ImportError, AttributeError, RuntimeError, OSError):
        bundled = None
    if isinstance(bundled, str) and bundled.strip():
        return bundled
    raise AudioTranscodeError(
        "ffmpeg is not available; install ffmpeg or pip install -e '.[media]' (imageio-ffmpeg)"
    )


@dataclass(frozen=True)
class FfmpegMp3Transcoder:
    """Encode 16-bit PCM turns to headerless CBR MP3 frames via ``ffmpeg``."""

    ffmpeg_exe: str
    bitrate_kbps: int = DEFAULT_MP3_BITRATE_KBPS
    timeout_seconds: float = DEFAULT_TRANSCODE_TIMEOUT_SECONDS
    runner: Callable[..., subprocess.CompletedProcess[bytes]] = subprocess.run

    def __post_init__(self) -> None:
        """Validate executable path, bitrate, timeout, and subprocess runner."""
        if (
            not isinstance(self.ffmpeg_exe, str)
            or not self.ffmpeg_exe.strip()
            or any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in self.ffmpeg_exe)
        ):
            raise AudioTranscodeError("ffmpeg_exe must be a single-line non-empty executable path")
        _require_int_in_range(
            self.bitrate_kbps, "bitrate_kbps", MIN_MP3_BITRATE_KBPS, MAX_MP3_BITRATE_KBPS
        )
        object.__setattr__(
            self,
            "timeout_seconds",
            _require_positive_float(self.timeout_seconds, "timeout_seconds"),
        )
        if not callable(self.runner):
            raise AudioTranscodeError("runner must be callable")

    def build_command(self, fmt: AudioFormat) -> tuple[str, ...]:
        """Return the ``ffmpeg`` argv that encodes ``fmt`` PCM on stdin to MP3 on stdout."""
        if not isinstance(fmt, AudioFormat):
            raise AudioTranscodeError(f"fmt must be an AudioFormat, got {fmt!r}")
        return (
            self.ffmpeg_exe,
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "s16le",
            "-ar",
            str(fmt.sample_rate_hz),
            "-ac",
            str(fmt.channels),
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
            f"{self.bitrate_kbps}k",
            "-f",
            "mp3",
            "pipe:1",
        )

    def encode_mp3(self, pcm: PcmAudio) -> bytes:
        """Encode ``pcm`` via ``ffmpeg`` and verify the resulting MP3 stream."""
        if not isinstance(pcm, PcmAudio):
            raise AudioTranscodeError(f"pcm must be a PcmAudio, got {pcm!r}")
        cmd = list(self.build_command(pcm.fmt))
        try:
            result = self.runner(
                cmd,
                input=pcm.pcm_bytes,
                capture_output=True,
                check=False,
                timeout=self.timeout_seconds,
            )
        except subprocess.TimeoutExpired:
            raise AudioTranscodeError(
                f"ffmpeg MP3 transcode timed out after {self.timeout_seconds}s"
            ) from None
        except OSError as error:
            raise AudioTranscodeError(f"ffmpeg failed to launch ({type(error).__name__})") from None
        if result.returncode != 0:
            raise AudioTranscodeError(f"ffmpeg MP3 transcode exited with code {result.returncode}")
        if result.stdout.startswith(_MP3_ID3_PREFIX):
            raise AudioTranscodeError(
                "ffmpeg prefixed the MP3 with an ID3v2 tag, so consecutive turns would not "
                "concatenate as headerless MP3 frames"
            )
        if not is_valid_mp3_bytes(result.stdout):
            raise AudioTranscodeError("ffmpeg returned invalid or empty MP3 output")
        return result.stdout


def default_mp3_transcoder() -> FfmpegMp3Transcoder:
    """Build the default ``ffmpeg`` MP3 transcoder, failing closed if unavailable."""
    return FfmpegMp3Transcoder(ffmpeg_exe=resolve_ffmpeg_executable())
