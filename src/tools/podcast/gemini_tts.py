"""Concrete Gemini multi-speaker TTS provider binding for the render seam (#6275, deliverable 1).

``tts_render`` owns the episode loop, the retry budget and the cost log but deliberately holds no
network call; this module is that missing wire. One turn is one ``generateContent`` request
carrying that host's prebuilt voice, so the two hosts are spoken by different voices without a
second renderer, and the text sent is exactly the cue-applied line the review approved.

Cost is recomputed from the provider's own ``usageMetadata`` across both input text tokens
(``promptTokenCount``) and generated audio output tokens (``candidatesTokenCount``) against
declared USD prices per million tokens; a reply missing either count is refused rather than
understating spend. Provider replies (``audio/L16`` PCM or ``audio/wav``) are decoded and
encoded to publishable MP3 frames through an injected :class:`Mp3Transcoder` seam.

The key comes from the environment only, is hidden from ``repr``, travels as a header and never a
URL query, and appears in no log or error message. Response bodies are not echoed either: a
provider error can quote anything, including the key that was just sent.
"""

from __future__ import annotations

import base64
import json
import math
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

import requests
from requests import Session

from src.tools.podcast.audio_transcode import (
    Mp3Transcoder,
    decode_gemini_audio,
    default_mp3_transcoder,
    is_valid_mp3_bytes,
)
from src.tools.podcast.episode_script import HOSTS
from src.tools.podcast.tts_render import RenderError, SynthesisOutcome, TransientSynthesisError

GEMINI_ENV_VARS = (
    "GEMINI_API_KEY",
    "GEMINI_TTS_MODEL",
    "GEMINI_TTS_INPUT_USD_PER_MTOKEN",
    "GEMINI_TTS_OUTPUT_USD_PER_MTOKEN",
)
GEMINI_API_ROOT = "https://generativelanguage.googleapis.com/v1beta/models"
API_KEY_HEADER = "x-goog-api-key"
TTS_TIMEOUT_SECONDS = 120.0
TRANSIENT_STATUSES = (429, 500, 502, 503, 504)
# requests.Timeout is deliberately absent: the audio may already have been generated and billed, so
# retrying a timeout can pay for the same turn twice. ConnectionError and ChunkedEncodingError stay
# retryable because requests also raises them for a failure before the provider is reached, but a
# reply that truncates after billing raises the same two types, so a retried turn can be paid for
# twice; the per-turn retry budget bounds that exposure rather than removing it.
RETRYABLE_ERRORS = (
    requests.exceptions.ConnectionError,
    requests.exceptions.ChunkedEncodingError,
)
TOKENS_PER_MILLION = 1_000_000
MAX_SPOKEN_CHARS = 4000
_KEY_VARIABLE, _MODEL_VARIABLE, _INPUT_PRICE_VARIABLE, _OUTPUT_PRICE_VARIABLE = GEMINI_ENV_VARS
_SAFE_SEGMENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_DECIMAL_PRICE = re.compile(r"^(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$")


class GeminiTtsError(RenderError):
    """Raised when Gemini TTS configuration, a request, or a reply breaks its contract.

    Subclasses ``RenderError`` so every caller that already refuses on a render failure
    (``episode_render``, ``generate_episode``) keeps refusing.
    """


def _require_key(value: object) -> str:
    """Return the key once it is proven to be one header-safe line, naming the variable."""
    if (
        not isinstance(value, str)
        or not value.strip()
        or any(ord(char) <= 0x20 or ord(char) == 0x7F for char in value)
    ):
        raise GeminiTtsError(f"{_KEY_VARIABLE} must be a single-line non-empty secret")
    return value


def _require_segment(value: object, name: str) -> str:
    """Return ``value`` when it is safe to place in a URL path or a JSON body unchanged."""
    if not isinstance(value, str) or _SAFE_SEGMENT.fullmatch(value) is None:
        raise GeminiTtsError(
            f"{name} must be a safe ASCII token without whitespace or control characters"
        )
    return value


def _require_price(value: object, name: str) -> float:
    """Return ``value`` as a finite non-negative price, rejecting bool and every non-number."""
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(float(value))
        or float(value) < 0
    ):
        raise GeminiTtsError(f"{name} must be a finite non-negative number, got {value!r}")
    return float(value)


def _require_timeout(value: object) -> float:
    """Return ``value`` as a finite positive timeout in seconds."""
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(float(value))
        or float(value) <= 0
    ):
        raise GeminiTtsError(f"timeout_seconds must be a finite positive number, got {value!r}")
    return float(value)


def _parse_decimal_price(raw: object, variable: str) -> float:
    """Parse one plain non-negative decimal USD price from an environment variable."""
    if not isinstance(raw, str) or _DECIMAL_PRICE.fullmatch(raw.strip()) is None:
        raise GeminiTtsError(f"{variable} must be a plain decimal USD price per million tokens")
    return float(raw.strip())


@dataclass(frozen=True)
class GeminiTtsConfig:
    """The model, declared input/output prices, timeout, and key for one render run."""

    api_key: str = field(repr=False)
    model: str
    usd_per_million_input_tokens: float
    usd_per_million_output_tokens: float
    timeout_seconds: float = TTS_TIMEOUT_SECONDS

    def __post_init__(self) -> None:
        """Refuse an unusable key, unsafe model id, bad token price, or bad timeout."""
        _require_key(self.api_key)
        _require_segment(self.model, _MODEL_VARIABLE)
        object.__setattr__(
            self,
            "usd_per_million_input_tokens",
            _require_price(self.usd_per_million_input_tokens, "usd_per_million_input_tokens"),
        )
        object.__setattr__(
            self,
            "usd_per_million_output_tokens",
            _require_price(self.usd_per_million_output_tokens, "usd_per_million_output_tokens"),
        )
        object.__setattr__(self, "timeout_seconds", _require_timeout(self.timeout_seconds))

    def request_url(self) -> str:
        """Return the ``generateContent`` endpoint for this model."""
        return f"{GEMINI_API_ROOT}/{self.model}:generateContent"


def load_config(env: Mapping[str, str] | None = None) -> GeminiTtsConfig:
    """Return the provider config from ``env`` (default ``os.environ``), naming any gap.

    A refusal states the variable it needs and never the value it already has.
    """
    source = os.environ if env is None else env
    for variable in GEMINI_ENV_VARS:
        if variable not in source:
            raise GeminiTtsError(
                f"{variable} is not set; Gemini TTS rendering needs {', '.join(GEMINI_ENV_VARS)}"
            )
    input_price = _parse_decimal_price(source[_INPUT_PRICE_VARIABLE], _INPUT_PRICE_VARIABLE)
    output_price = _parse_decimal_price(source[_OUTPUT_PRICE_VARIABLE], _OUTPUT_PRICE_VARIABLE)
    return GeminiTtsConfig(
        api_key=source[_KEY_VARIABLE],
        model=source[_MODEL_VARIABLE],
        usd_per_million_input_tokens=input_price,
        usd_per_million_output_tokens=output_price,
    )


def build_request(spoken_text: str, voice_id: str) -> dict[str, Any]:
    """Return the audio-only request body that speaks ``spoken_text`` in ``voice_id``."""
    return {
        "contents": [{"parts": [{"text": spoken_text}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice_id}}},
        },
    }


def _require_spoken(value: object) -> str:
    """Return the line to speak, refusing empty text, a second line, and an unbudgeted prompt."""
    if isinstance(value, bool) or not isinstance(value, str) or not value.strip():
        raise GeminiTtsError(f"spoken_text must be a non-empty string, got {value!r}")
    if any(char in value for char in "\r\n"):
        raise GeminiTtsError("spoken_text must be one spoken line")
    if len(value) > MAX_SPOKEN_CHARS:
        raise GeminiTtsError(
            f"spoken_text is too long to bill safely: {len(value)} > {MAX_SPOKEN_CHARS}"
        )
    return value


def _candidate_parts(candidates: object) -> tuple[dict[str, Any], ...]:
    """Return exactly one candidate's parts, refusing an absent or ambiguous answer."""
    if not isinstance(candidates, list) or not candidates:
        raise GeminiTtsError("no audio in the Gemini TTS reply: it returned no candidate")
    if len(candidates) > 1:
        raise GeminiTtsError(f"more than one candidate in the Gemini TTS reply ({len(candidates)})")
    first = candidates[0]
    content = first.get("content") if isinstance(first, dict) else None
    parts = content.get("parts") if isinstance(content, dict) else None
    if not isinstance(parts, list):
        reason = first.get("finishReason") if isinstance(first, dict) else None
        raise GeminiTtsError(f"no audio part in the Gemini TTS reply (finishReason {reason!r})")
    return tuple(part for part in parts if isinstance(part, dict))


def _decoded_audio(parts: tuple[dict[str, Any], ...]) -> tuple[bytes, str]:
    """Return the one inline audio chunk as bytes plus the MIME type the provider declared."""
    inline = [part["inlineData"] for part in parts if isinstance(part.get("inlineData"), dict)]
    if not inline:
        raise GeminiTtsError("no audio part in the Gemini TTS reply: every part was non-audio")
    if len(inline) > 1:
        raise GeminiTtsError(
            f"more than one inline audio part in the Gemini TTS reply ({len(inline)})"
        )
    declared, encoded = inline[0].get("mimeType"), inline[0].get("data")
    if not isinstance(declared, str) or not declared:
        raise GeminiTtsError(
            f"Gemini TTS inline audio declares no usable mimeType, got {declared!r}"
        )
    if not isinstance(encoded, str):
        raise GeminiTtsError("Gemini TTS inline audio data must be a base64 string")
    try:
        audio = base64.b64decode(encoded, validate=True)
    except Exception as error:
        raise GeminiTtsError(
            f"Gemini TTS inline audio is not valid base64: {type(error).__name__}"
        ) from None
    if not audio:
        raise GeminiTtsError("Gemini TTS inline audio is an empty payload")
    return audio, declared


def _require_positive_tokens(usage: Mapping[str, Any], field_name: str) -> int:
    """Return ``usage[field_name]`` as a positive int, rejecting bool and non-integers."""
    tokens = usage.get(field_name)
    if isinstance(tokens, bool) or not isinstance(tokens, int) or tokens <= 0:
        raise GeminiTtsError(f"{field_name} must be a positive integer, got {tokens!r}")
    return tokens


def _cost(payload: Mapping[str, Any], config: GeminiTtsConfig) -> float:
    """Return the billed cost recomputed from input text and audio output token usage."""
    usage = payload.get("usageMetadata")
    if not isinstance(usage, dict):
        raise GeminiTtsError(
            "Gemini TTS reply has no usageMetadata; refusing to log an unverified cost"
        )
    prompt_tokens = _require_positive_tokens(usage, "promptTokenCount")
    output_tokens = _require_positive_tokens(usage, "candidatesTokenCount")
    total = (
        config.usd_per_million_input_tokens * prompt_tokens
        + config.usd_per_million_output_tokens * output_tokens
    ) / TOKENS_PER_MILLION
    if not math.isfinite(total):
        raise GeminiTtsError("computed Gemini TTS token cost is not finite")
    return total


def _new_session() -> Session:
    """Return the HTTP session one provider run sends its requests through."""
    return Session()


def _new_transcoder() -> Mp3Transcoder:
    """Return the default MP3 transcoder for PCM/WAV Gemini TTS replies."""
    return default_mp3_transcoder()


@dataclass(frozen=True)
class GeminiTtsSynthesizer:
    """Binds one ``Synthesizer`` call to one Gemini ``generateContent`` request + MP3 encode."""

    config: GeminiTtsConfig
    session: Session
    transcoder: Mp3Transcoder

    def __post_init__(self) -> None:
        """Refuse a config, session, or transcoder this module cannot vouch for."""
        if not isinstance(self.config, GeminiTtsConfig):
            raise GeminiTtsError(f"config must be a GeminiTtsConfig, got {self.config!r}")
        if not isinstance(self.session, Session):
            raise GeminiTtsError(f"session must be a requests.Session, got {self.session!r}")
        if not callable(getattr(self.transcoder, "encode_mp3", None)):
            raise GeminiTtsError("transcoder must provide a callable encode_mp3 method")

    def _reply(self, body: dict[str, Any]) -> dict[str, Any]:
        """Post one request and return its parsed JSON object, classifying every failure."""
        try:
            with self.session.post(
                self.config.request_url(),
                json=body,
                headers={API_KEY_HEADER: self.config.api_key},
                timeout=self.config.timeout_seconds,
                allow_redirects=False,
            ) as answer:
                status, text = answer.status_code, answer.text
        except requests.Timeout as error:
            raise GeminiTtsError(
                f"Gemini TTS did not answer within {self.config.timeout_seconds}s; refusing to retry "
                f"because the turn may already be billed ({type(error).__name__})"
            ) from None
        except RETRYABLE_ERRORS as error:
            raise TransientSynthesisError(
                f"Gemini TTS request failed before answering ({type(error).__name__})"
            ) from None
        except requests.exceptions.RequestException as error:
            raise GeminiTtsError(
                f"Gemini TTS request failed with a non-retryable transport error "
                f"({type(error).__name__})"
            ) from None
        if status in TRANSIENT_STATUSES:
            raise TransientSynthesisError(
                f"Gemini TTS answered HTTP {status}, which may succeed later"
            )
        if status != 200:
            raise GeminiTtsError(f"Gemini TTS refused the request with HTTP {status}")
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            raise GeminiTtsError("Gemini TTS reply is not JSON") from None
        if not isinstance(payload, dict):
            raise GeminiTtsError(
                f"Gemini TTS replied with a JSON {type(payload).__name__}, not an object"
            )
        return payload

    def synthesize(self, *, voice_id: str, speaker: str, spoken_text: str) -> SynthesisOutcome:
        """Return transcoded MP3 audio and input+output token cost for one spoken turn."""
        if speaker not in HOSTS:
            raise GeminiTtsError(f"speaker must be one of {HOSTS}, got {speaker!r}")
        text, voice = _require_spoken(spoken_text), _require_segment(voice_id, "voice_id")
        payload = self._reply(build_request(text, voice))
        raw_audio, declared = _decoded_audio(_candidate_parts(payload.get("candidates")))
        cost_usd = _cost(payload, self.config)
        try:
            mp3 = self.transcoder.encode_mp3(decode_gemini_audio(raw_audio, declared))
            if not is_valid_mp3_bytes(mp3):
                raise GeminiTtsError("MP3 transcoder did not return valid MP3 bytes")
        except Exception as error:
            raise GeminiTtsError(
                f"Gemini TTS turn failed after billing about {cost_usd:.6f} USD: {error}"
            ) from None
        return SynthesisOutcome(audio=mp3, cost_usd=cost_usd)


def provider_from_environment(
    env: Mapping[str, str] | None = None,
    *,
    session: Session | None = None,
    transcoder: Mp3Transcoder | None = None,
) -> GeminiTtsSynthesizer | None:
    """Return a Gemini provider when the environment configures one, else ``None``.

    No variable set at all means the feature is unconfigured, which the caller reports as such.
    Half a configuration or a missing MP3 transcoder raises before opening any HTTP session.
    """
    source = os.environ if env is None else env
    if not any(variable in source for variable in GEMINI_ENV_VARS):
        return None
    cfg = load_config(source)
    resolved_transcoder = _new_transcoder() if transcoder is None else transcoder
    resolved_session = _new_session() if session is None else session
    return GeminiTtsSynthesizer(cfg, resolved_session, resolved_transcoder)
