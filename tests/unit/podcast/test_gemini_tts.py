"""Tests for the concrete Gemini multi-speaker TTS provider binding (#6275, deliverable 1)."""

from __future__ import annotations

import base64
import json
import wave
from io import BytesIO
from typing import Any

import pytest
import requests

from src.tools.podcast import episode_script as es
from src.tools.podcast import gemini_tts, tts_render
from src.tools.podcast.audio_transcode import AudioTranscodeError, PcmAudio
from src.tools.podcast.gemini_tts import (
    GeminiTtsConfig,
    GeminiTtsError,
    GeminiTtsSynthesizer,
    load_config,
    provider_from_environment,
)
from src.tools.podcast.tts_render import SynthesisOutcome, TransientSynthesisError

pytestmark = pytest.mark.unit

KEY = "gemini-test-key-value-0123456789"
MODEL = "gemini-2.5-flash-preview-tts"
VOICE = "Kore"
PCM_MIME = "audio/L16;codec=pcm;rate=24000"
PCM_BYTES = b"\x01\x00\x02\x00\xff\x7f\x00\x80"
MP3_PREFIX = b"\xff\xfb\x90\x00"
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
ENV = {
    "GEMINI_API_KEY": KEY,
    "GEMINI_TTS_MODEL": MODEL,
    "GEMINI_TTS_INPUT_USD_PER_MTOKEN": "0.50",
    "GEMINI_TTS_OUTPUT_USD_PER_MTOKEN": "10.00",
}
VOICES = {"host_a": "Kore", "host_b": "Puck"}
SCRIPT = es.EpisodeScript(
    lesson_id="ep002-shaft-rebound",
    title="Shaft Rebound",
    learning_objective="State the rebound rule.",
    recall_question="What sets the rebound angle?",
    cues=(("ZTCF", "zee-tee-see-ef"),),
    claims=(
        es.Claim(
            "c1", "ZTCF sets the target.", "https://affinedrift.com/a.html", "sets the target"
        ),
    ),
    turns=(
        es.Turn("host_a", "ZTCF target is quoted here.", ("c1",)),
        es.Turn("host_b", "The other host answers.", ()),
    ),
)


def make_wav(pcm: bytes = PCM_BYTES, rate: int = 24_000) -> bytes:
    """Return a valid 16-bit mono WAV container around ``pcm``."""
    buf = BytesIO()
    with wave.open(buf, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(rate)
        writer.writeframes(pcm)
    return buf.getvalue()


def made(status: int = 200, body: str = "") -> requests.Response:
    """Return a response the provider can read without any network access."""
    response = requests.Response()
    response.status_code = status
    response._content = body.encode("utf-8")
    response.raw = BytesIO()
    return response


def audio_body(
    mime: str = PCM_MIME,
    data: bytes = PCM_BYTES,
    prompt_tokens: Any = 900,
    output_tokens: Any = 2400,
    chunks: int = 1,
) -> str:
    """Return a generateContent JSON reply carrying ``chunks`` inline audio parts."""
    part = {"inlineData": {"mimeType": mime, "data": base64.b64encode(data).decode("ascii")}}
    payload: dict[str, Any] = {
        "candidates": [{"content": {"parts": [part] * chunks}, "finishReason": "STOP"}]
    }
    if prompt_tokens is not None or output_tokens is not None:
        usage: dict[str, Any] = {}
        if prompt_tokens is not None:
            usage["promptTokenCount"] = prompt_tokens
        if output_tokens is not None:
            usage["candidatesTokenCount"] = output_tokens
        payload["usageMetadata"] = usage
    return json.dumps(payload)


class FakeGemini(requests.Session):
    """Answer generateContent calls from a queue and record every request."""

    def __init__(self, replies: list[Any]) -> None:
        super().__init__()
        self.replies = list(replies)
        self.calls: list[dict[str, Any]] = []

    def post(self, url: str, **kwargs: Any) -> requests.Response:
        self.calls.append({"url": url, **kwargs})
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


class FakeTranscoder:
    """Record decoded PCM inputs and return deterministic valid MP3 frames."""

    def __init__(self, reply: bytes | None = None) -> None:
        self.received: list[PcmAudio] = []
        self._reply = reply

    def encode_mp3(self, pcm: PcmAudio) -> bytes:
        self.received.append(pcm)
        if self._reply is not None:
            return self._reply
        return MP3_PREFIX + pcm.pcm_bytes


def config(**overrides: Any) -> GeminiTtsConfig:
    """Return a valid config with ``overrides`` applied."""
    values: dict[str, Any] = {
        "api_key": KEY,
        "model": MODEL,
        "usd_per_million_input_tokens": 0.5,
        "usd_per_million_output_tokens": 10.0,
    }
    values.update(overrides)
    return GeminiTtsConfig(**values)  # type: ignore[arg-type]


def bound(
    replies: list[Any], *, transcoder: FakeTranscoder | None = None
) -> tuple[GeminiTtsSynthesizer, FakeGemini, FakeTranscoder]:
    """Return a provider bound to a fake session and transcoder."""
    session = FakeGemini(replies)
    codec = FakeTranscoder() if transcoder is None else transcoder
    return GeminiTtsSynthesizer(config=config(), session=session, transcoder=codec), session, codec


def speak(synth: GeminiTtsSynthesizer, text: str = "one line") -> SynthesisOutcome:
    """Call the seam exactly the way ``tts_render`` does."""
    return synth.synthesize(voice_id=VOICE, speaker="host_a", spoken_text=text)


def test_load_config_reads_the_four_environment_variables() -> None:
    loaded = load_config(ENV)
    assert loaded.model == MODEL and loaded.request_url() == URL
    assert loaded.usd_per_million_input_tokens == pytest.approx(0.5)
    assert loaded.usd_per_million_output_tokens == pytest.approx(10.0)
    assert loaded.timeout_seconds == gemini_tts.TTS_TIMEOUT_SECONDS


@pytest.mark.parametrize("missing", sorted(ENV))
def test_load_config_names_the_absent_variable_without_its_value(missing: str) -> None:
    with pytest.raises(GeminiTtsError, match=missing) as caught:
        load_config({name: value for name, value in ENV.items() if name != missing})
    assert KEY not in str(caught.value)


@pytest.mark.parametrize("value", ["", "   ", "x\r\nx", "x\x00y"])
def test_load_config_refuses_an_unusable_api_key(value: str) -> None:
    with pytest.raises(GeminiTtsError, match="GEMINI_API_KEY"):
        load_config({**ENV, "GEMINI_API_KEY": value})


@pytest.mark.parametrize("value", ["../../etc/passwd", "a b", "a\nb", "model:latest", ""])
def test_load_config_refuses_a_model_that_is_not_a_safe_url_segment(value: str) -> None:
    with pytest.raises(GeminiTtsError, match="GEMINI_TTS_MODEL"):
        load_config({**ENV, "GEMINI_TTS_MODEL": value})


@pytest.mark.parametrize(
    "variable", ["GEMINI_TTS_INPUT_USD_PER_MTOKEN", "GEMINI_TTS_OUTPUT_USD_PER_MTOKEN"]
)
@pytest.mark.parametrize(
    "value",
    ["abc", "", " ", "NaN", "Infinity", "-Infinity", "-1", "1e", "None", "0x3", "1_0", "+3"],
)
def test_load_config_refuses_a_price_that_is_not_a_plain_non_negative_number(
    variable: str, value: str
) -> None:
    with pytest.raises(GeminiTtsError, match=variable):
        load_config({**ENV, variable: value})


def test_config_hides_the_key_and_refuses_bad_prices_or_timeout() -> None:
    assert KEY not in repr(config())
    for field_name in ("usd_per_million_input_tokens", "usd_per_million_output_tokens"):
        for bad in (True, "1", float("nan"), float("inf"), -0.5):
            with pytest.raises(GeminiTtsError, match=field_name):
                config(**{field_name: bad})
    for bad_timeout in (True, 0, -5.0, float("nan"), float("inf"), "120"):
        with pytest.raises(GeminiTtsError, match="timeout_seconds"):
            config(timeout_seconds=bad_timeout)


def test_build_request_asks_for_one_prebuilt_voice_and_audio_only_output() -> None:
    body = gemini_tts.build_request("ZTCF target is measured", VOICE)
    assert body["contents"] == [{"parts": [{"text": "ZTCF target is measured"}]}]
    generation = body["generationConfig"]
    assert generation["responseModalities"] == ["AUDIO"]
    assert generation["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"] == {"voiceName": VOICE}


def test_synthesize_transcodes_pcm_and_bills_both_input_and_output_tokens() -> None:
    synth, session, codec = bound([made(200, audio_body(prompt_tokens=900, output_tokens=2400))])
    outcome = speak(synth)
    expected_cost = (900 * 0.5 + 2400 * 10.0) / 1_000_000
    assert outcome.audio == MP3_PREFIX + PCM_BYTES
    assert outcome.cost_usd == pytest.approx(expected_cost)
    assert len(codec.received) == 1 and codec.received[0].fmt.sample_rate_hz == 24_000
    [call] = session.calls
    assert call["url"] == URL and call["json"] == gemini_tts.build_request("one line", VOICE)
    assert call["headers"] == {"x-goog-api-key": KEY}
    assert call["timeout"] == gemini_tts.TTS_TIMEOUT_SECONDS and call["allow_redirects"] is False


def test_synthesize_transcodes_wav_replies_from_newer_models() -> None:
    wav_payload = make_wav(PCM_BYTES, rate=24_000)
    synth, _, codec = bound(
        [
            made(
                200,
                audio_body(
                    mime="audio/wav", data=wav_payload, prompt_tokens=100, output_tokens=500
                ),
            )
        ]
    )
    outcome = speak(synth)
    assert outcome.audio == MP3_PREFIX + PCM_BYTES
    assert codec.received[0].pcm_bytes == PCM_BYTES
    assert outcome.cost_usd == pytest.approx((100 * 0.5 + 500 * 10.0) / 1_000_000)


def test_the_key_never_reaches_the_url_or_a_refusal_message() -> None:
    synth, session, _ = bound([made(400, f"quota {KEY} exceeded")])
    with pytest.raises(GeminiTtsError) as caught:
        speak(synth)
    assert KEY not in str(caught.value) and KEY not in session.calls[0]["url"]


@pytest.mark.parametrize("status", [429, 500, 502, 503, 504])
def test_transient_provider_statuses_are_retryable(status: int) -> None:
    synth, _, _ = bound([made(status, "busy")])
    with pytest.raises(TransientSynthesisError, match=str(status)):
        speak(synth)


@pytest.mark.parametrize("status", [400, 401, 403, 404, 409])
def test_permanent_provider_statuses_refuse_without_a_second_request(status: int) -> None:
    synth, session, _ = bound([made(status, "bad"), made(200, audio_body())])
    with pytest.raises(GeminiTtsError, match=f"HTTP {status}"):
        speak(synth)
    assert len(session.calls) == 1


@pytest.mark.parametrize(
    "blip",
    [
        requests.exceptions.ConnectionError("closed"),
        requests.exceptions.ChunkedEncodingError("short"),
    ],
)
def test_a_network_blip_before_a_full_reply_is_retryable(blip: Exception) -> None:
    synth, _, _ = bound([blip])
    with pytest.raises(TransientSynthesisError):
        speak(synth)


def test_a_timeout_is_not_retried_because_the_audio_may_already_be_billed() -> None:
    """Retrying a read timeout can pay twice for one turn, so it must be a loud refusal."""
    synth, session, _ = bound([requests.Timeout("slow"), made(200, audio_body())])
    with pytest.raises(GeminiTtsError, match="may already be billed"):
        speak(synth)
    assert len(session.calls) == 1


def test_a_failed_transcode_still_names_the_amount_already_billed() -> None:
    class Boom(FakeTranscoder):
        def encode_mp3(self, pcm: PcmAudio) -> bytes:
            raise AudioTranscodeError("ffmpeg MP3 transcode exited with code 1")

    synth, _, _ = bound([made(200, audio_body())], transcoder=Boom())
    with pytest.raises(GeminiTtsError, match="failed after billing about") as caught:
        speak(synth)
    assert "0.024450" in str(caught.value) and "exited with code 1" in str(caught.value)


def test_a_transport_loop_is_not_mistaken_for_a_transient_failure() -> None:
    """A redirect loop will not succeed on retry, so it must not consume the retry budget."""
    synth, _, _ = bound([requests.exceptions.TooManyRedirects("loop")])
    with pytest.raises(GeminiTtsError, match="non-retryable"):
        speak(synth)


@pytest.mark.parametrize(
    ("body", "match"),
    [
        ('{"candidates": []}', "no audio"),
        ('{"candidates": {}}', "no audio"),
        ('{"candidates": ["notadict"]}', "no audio"),
        ('{"candidates": [{}, {}]}', "more than one"),
        ('{"candidates": [{"content": null}]}', "no audio"),
        ('{"candidates": [{"content": "blocked"}]}', "no audio"),
        ('{"candidates": [{"content": {"parts": null}}]}', "no audio"),
        ('{"candidates": [{"content": {"parts": [{"text": "sorry"}]}}]}', "no audio"),
        (audio_body(chunks=2), "more than one"),
        (audio_body(mime="audio/mpeg"), "unsupported"),
        (audio_body(mime="application/json"), "unsupported"),
        (audio_body(data=b""), "empty"),
        (audio_body(prompt_tokens=None, output_tokens=None), "usageMetadata"),
        (audio_body(prompt_tokens=None, output_tokens=500), "promptTokenCount"),
        (audio_body(prompt_tokens=900, output_tokens=None), "candidatesTokenCount"),
        (audio_body(prompt_tokens=0), "promptTokenCount"),
        (audio_body(prompt_tokens="900"), "promptTokenCount"),
        (audio_body(prompt_tokens=-3), "promptTokenCount"),
        (audio_body(prompt_tokens=True), "promptTokenCount"),
        (audio_body(output_tokens=0), "candidatesTokenCount"),
        (audio_body(output_tokens="2400"), "candidatesTokenCount"),
        (audio_body(output_tokens=-1), "candidatesTokenCount"),
        (audio_body(output_tokens=True), "candidatesTokenCount"),
        ("not json at all", "not JSON"),
        ("[1, 2]", "not an object"),
        (
            '{"candidates": [{"content": {"parts": [{"inlineData": {"data": "AAAA"}}]}}]}',
            "mimeType",
        ),
        (
            '{"candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "audio/wav", "data": 7}}]}}]}',
            "base64 string",
        ),
        (
            '{"candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "audio/wav", "data": "!!!"}}]}}]}',
            "base64:",
        ),
    ],
)
def test_a_reply_this_module_cannot_vouch_for_is_refused(body: str, match: str) -> None:
    synth, _, _ = bound([made(200, body)])
    with pytest.raises(tts_render.RenderError, match=match):
        speak(synth)


def test_synthesize_refuses_invalid_transcoder_output() -> None:
    synth, _, _ = bound([made(200, audio_body())], transcoder=FakeTranscoder(reply=b"not-mp3"))
    with pytest.raises(GeminiTtsError, match="valid MP3"):
        speak(synth)


def test_a_refusal_never_echoes_the_response_body() -> None:
    body = json.dumps(
        {"candidates": [], "promptFeedback": {"blockReason": "unsafe text mentioning nope"}}
    )
    synth, _, _ = bound([made(200, body)])
    with pytest.raises(GeminiTtsError, match="no audio") as caught:
        speak(synth)
    assert "mentioning nope" not in str(caught.value)


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"voice_id": "", "speaker": "host_a", "spoken_text": "ok"}, "voice_id"),
        ({"voice_id": "Ko/re", "speaker": "host_a", "spoken_text": "ok"}, "voice_id"),
        ({"voice_id": VOICE, "speaker": "host_c", "spoken_text": "ok"}, "speaker"),
        ({"voice_id": VOICE, "speaker": True, "spoken_text": "ok"}, "speaker"),
        ({"voice_id": VOICE, "speaker": "host_a", "spoken_text": "  "}, "spoken_text"),
        ({"voice_id": VOICE, "speaker": "host_a", "spoken_text": 12}, "spoken_text"),
        ({"voice_id": VOICE, "speaker": "host_a", "spoken_text": "a\nb"}, "spoken_text"),
        ({"voice_id": VOICE, "speaker": "host_a", "spoken_text": "x" * 4001}, "too long"),
    ],
)
def test_a_request_that_breaks_the_contract_never_leaves_the_process(
    kwargs: dict[str, Any], match: str
) -> None:
    synth, session, _ = bound([made(200, audio_body())])
    with pytest.raises(GeminiTtsError, match=match):
        synth.synthesize(**kwargs)
    assert session.calls == []


def test_the_provider_refuses_a_config_session_or_transcoder_it_cannot_vouch_for() -> None:
    codec = FakeTranscoder()
    with pytest.raises(GeminiTtsError, match="GeminiTtsConfig"):
        GeminiTtsSynthesizer(config="nope", session=FakeGemini([]), transcoder=codec)  # type: ignore[arg-type]
    with pytest.raises(GeminiTtsError, match="requests.Session"):
        GeminiTtsSynthesizer(config=config(), session=object(), transcoder=codec)  # type: ignore[arg-type]
    with pytest.raises(GeminiTtsError, match="transcoder"):
        GeminiTtsSynthesizer(config=config(), session=FakeGemini([]), transcoder=object())  # type: ignore[arg-type]


def test_each_turn_is_spoken_by_its_own_host_voice_from_the_approved_line() -> None:
    session = FakeGemini(
        [
            made(200, audio_body(data=b"\x01\x00\x02\x00", prompt_tokens=1000, output_tokens=2000)),
            made(
                200,
                audio_body(
                    mime="audio/wav",
                    data=make_wav(b"\x03\x00\x04\x00"),
                    prompt_tokens=2000,
                    output_tokens=4000,
                ),
            ),
        ]
    )
    codec = FakeTranscoder()
    result = tts_render.render_episode(
        SCRIPT,
        GeminiTtsSynthesizer(config=config(), session=session, transcoder=codec),
        voices=VOICES,
    )
    assert result.audio == MP3_PREFIX + b"\x01\x00\x02\x00" + MP3_PREFIX + b"\x03\x00\x04\x00"
    assert [segment.voice_id for segment in result.log.segments] == ["Kore", "Puck"]
    assert [call["json"]["contents"][0]["parts"][0]["text"] for call in session.calls] == [
        "zee-tee-see-ef target is quoted here.",
        "The other host answers.",
    ]
    expected_cost = (3000 * 0.5 + 6000 * 10.0) / 1_000_000
    assert result.log.total_cost_usd == pytest.approx(expected_cost)
    tts_render.verify_render_log(SCRIPT, result.log, voices=VOICES)


def test_a_transient_retry_is_paid_for_once_and_counted_twice() -> None:
    """Three provider calls for two turns: the audio is taken twice, the attempts count three."""
    session = FakeGemini(
        [
            made(429, "busy"),
            made(200, audio_body(data=b"\x01\x00\x02\x00", prompt_tokens=1000, output_tokens=2000)),
            made(200, audio_body(data=b"\x03\x00\x04\x00", prompt_tokens=2000, output_tokens=4000)),
        ]
    )
    result = tts_render.render_episode(
        SCRIPT,
        GeminiTtsSynthesizer(config=config(), session=session, transcoder=FakeTranscoder()),
        voices=VOICES,
    )
    assert result.log.attempts == 3 and result.log.retries == 1
    assert result.log.total_cost_usd == pytest.approx((3000 * 0.5 + 6000 * 10.0) / 1_000_000)


def test_provider_from_environment_is_absent_only_when_nothing_is_set() -> None:
    assert provider_from_environment({}) is None


def test_provider_from_environment_refuses_a_half_configured_environment() -> None:
    with pytest.raises(GeminiTtsError, match="GEMINI_TTS_MODEL"):
        provider_from_environment(
            {name: value for name, value in ENV.items() if name != "GEMINI_TTS_MODEL"}
        )


def test_provider_from_environment_fails_before_opening_session_when_transcoder_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    opened: list[str] = []
    monkeypatch.setattr(gemini_tts, "_new_session", lambda: opened.append("session"))
    monkeypatch.setattr(
        gemini_tts,
        "_new_transcoder",
        lambda: (_ for _ in ()).throw(AudioTranscodeError("ffmpeg missing")),
    )
    with pytest.raises(AudioTranscodeError, match="ffmpeg missing"):
        provider_from_environment(ENV)
    assert opened == []


def test_provider_from_environment_builds_a_usable_synthesizer() -> None:
    session = FakeGemini([made(200, audio_body())])
    provider = provider_from_environment(ENV, session=session, transcoder=FakeTranscoder())
    assert isinstance(provider, GeminiTtsSynthesizer)
    assert speak(provider).audio == MP3_PREFIX + PCM_BYTES
