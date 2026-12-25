"""Tests for the concrete Gemini multi-speaker TTS provider binding (#6275, deliverable 1)."""

from __future__ import annotations

import base64
import json
from io import BytesIO
from typing import Any

import pytest
import requests

from src.tools.podcast import episode_script as es
from src.tools.podcast import gemini_tts, tts_render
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
MP3 = b"ID3-fake-mp3-payload"
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
ENV = {"GEMINI_API_KEY": KEY, "GEMINI_TTS_MODEL": MODEL, "GEMINI_TTS_USD_PER_MTOKEN": "3.50"}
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


def made(status: int = 200, body: str = "") -> requests.Response:
    """Return a response the provider can read without any network access."""
    response = requests.Response()
    response.status_code = status
    response._content = body.encode("utf-8")
    response.raw = BytesIO()
    return response


def audio_body(
    mime: str = "audio/mpeg", data: bytes = MP3, tokens: Any = 900, chunks: int = 1
) -> str:
    """Return a generateContent JSON reply carrying ``chunks`` inline audio parts."""
    part = {"inlineData": {"mimeType": mime, "data": base64.b64encode(data).decode("ascii")}}
    payload: dict[str, Any] = {
        "candidates": [{"content": {"parts": [part] * chunks}, "finishReason": "STOP"}]
    }
    if tokens is not None:
        payload["usageMetadata"] = {"promptTokenCount": tokens, "totalTokenCount": tokens}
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


def config(**overrides: Any) -> GeminiTtsConfig:
    """Return a valid config with ``overrides`` applied."""
    values: dict[str, Any] = {"api_key": KEY, "model": MODEL, "usd_per_million_input_tokens": 3.5}
    values.update(overrides)
    return GeminiTtsConfig(**values)  # type: ignore[arg-type]


def bound(replies: list[Any]) -> tuple[GeminiTtsSynthesizer, FakeGemini]:
    """Return a provider bound to a fake session, plus that session."""
    session = FakeGemini(replies)
    return GeminiTtsSynthesizer(config=config(), session=session), session


def speak(synth: GeminiTtsSynthesizer, text: str = "one line") -> SynthesisOutcome:
    """Call the seam exactly the way ``tts_render`` does."""
    return synth.synthesize(voice_id=VOICE, speaker="host_a", spoken_text=text)


def test_load_config_reads_the_three_environment_variables() -> None:
    loaded = load_config(ENV)
    assert loaded.model == MODEL and loaded.request_url() == URL
    assert loaded.usd_per_million_input_tokens == pytest.approx(3.5)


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
    "value",
    ["abc", "", " ", "NaN", "Infinity", "-Infinity", "-1", "1e", "None", "0x3", "1_0", "+3"],
)
def test_load_config_refuses_a_price_that_is_not_a_plain_non_negative_number(value: str) -> None:
    with pytest.raises(GeminiTtsError, match="GEMINI_TTS_USD_PER_MTOKEN"):
        load_config({**ENV, "GEMINI_TTS_USD_PER_MTOKEN": value})


def test_config_hides_the_key_and_refuses_a_price_that_is_not_a_number() -> None:
    assert KEY not in repr(config())
    for bad in (True, "1", float("nan"), float("inf"), -0.5):
        with pytest.raises(GeminiTtsError, match="usd_per_million_input_tokens"):
            config(usd_per_million_input_tokens=bad)


def test_build_request_asks_for_one_prebuilt_voice_and_audio_only_output() -> None:
    body = gemini_tts.build_request("ZTCF target is measured", VOICE)
    assert body["contents"] == [{"parts": [{"text": "ZTCF target is measured"}]}]
    generation = body["generationConfig"]
    assert generation["responseModalities"] == ["AUDIO"]
    assert generation["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"] == {"voiceName": VOICE}


def test_synthesize_returns_provider_audio_and_recomputed_token_cost() -> None:
    synth, session = bound([made(200, audio_body(tokens=900))])
    outcome = speak(synth)
    assert (outcome.audio, outcome.cost_usd) == (MP3, pytest.approx(900 / 1_000_000 * 3.5))
    [call] = session.calls
    assert call["url"] == URL and call["json"] == gemini_tts.build_request("one line", VOICE)
    assert call["headers"] == {"x-goog-api-key": KEY}
    assert call["timeout"] == gemini_tts.TIMEOUT_SECONDS and call["allow_redirects"] is False


def test_the_key_never_reaches_the_url_or_a_refusal_message() -> None:
    synth, session = bound([made(400, f"quota {KEY} exceeded")])
    with pytest.raises(GeminiTtsError) as caught:
        speak(synth)
    assert KEY not in str(caught.value) and KEY not in session.calls[0]["url"]


@pytest.mark.parametrize("status", [429, 500, 502, 503, 504])
def test_transient_provider_statuses_are_retryable(status: int) -> None:
    synth, _ = bound([made(status, "busy")])
    with pytest.raises(TransientSynthesisError, match=str(status)):
        speak(synth)


@pytest.mark.parametrize("status", [400, 401, 403, 404, 409])
def test_permanent_provider_statuses_refuse_without_a_second_request(status: int) -> None:
    synth, session = bound([made(status, "bad"), made(200, audio_body())])
    with pytest.raises(GeminiTtsError, match=f"HTTP {status}"):
        speak(synth)
    assert len(session.calls) == 1


@pytest.mark.parametrize(
    "blip",
    [
        requests.ConnectionError("closed"),
        requests.Timeout("slow"),
        requests.exceptions.ChunkedEncodingError("short"),
    ],
)
def test_a_network_blip_before_a_full_reply_is_retryable(blip: Exception) -> None:
    synth, _ = bound([blip])
    with pytest.raises(TransientSynthesisError):
        speak(synth)


def test_a_transport_loop_is_not_mistaken_for_a_transient_failure() -> None:
    """A redirect loop will not succeed on retry, so it must not consume the retry budget."""
    synth, _ = bound([requests.exceptions.TooManyRedirects("loop")])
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
        (audio_body(mime="audio/L16;rate=24000"), "audio/mpeg"),
        (audio_body(mime="application/json"), "audio/mpeg"),
        (audio_body(data=b""), "empty"),
        (audio_body(tokens=None), "usageMetadata"),
        (audio_body(tokens=0), "promptTokenCount"),
        (audio_body(tokens="900"), "promptTokenCount"),
        (audio_body(tokens=-3), "promptTokenCount"),
        (audio_body(tokens=True), "promptTokenCount"),
        ("not json at all", "not JSON"),
        ("[1, 2]", "not an object"),
        (
            '{"candidates": [{"content": {"parts": [{"inlineData": {"data": "AAAA"}}]}}]}',
            "mimeType",
        ),
        (
            '{"candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "audio/mpeg", "data": 7}}]}}]}',
            "base64 string",
        ),
        (
            '{"candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "audio/mpeg", "data": "!!!"}}]}}]}',
            "base64:",
        ),
    ],
)
def test_a_reply_this_module_cannot_vouch_for_is_refused(body: str, match: str) -> None:
    synth, _ = bound([made(200, body)])
    with pytest.raises(GeminiTtsError, match=match):
        speak(synth)


def test_a_refusal_never_echoes_the_response_body() -> None:
    body = json.dumps(
        {"candidates": [], "promptFeedback": {"blockReason": "unsafe text mentioning nope"}}
    )
    synth, _ = bound([made(200, body)])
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
    synth, session = bound([made(200, audio_body())])
    with pytest.raises(GeminiTtsError, match=match):
        synth.synthesize(**kwargs)
    assert session.calls == []


def test_the_provider_refuses_a_config_or_session_it_cannot_vouch_for() -> None:
    with pytest.raises(GeminiTtsError, match="GeminiTtsConfig"):
        GeminiTtsSynthesizer(config="nope", session=FakeGemini([]))  # type: ignore[arg-type]
    with pytest.raises(GeminiTtsError, match="requests.Session"):
        GeminiTtsSynthesizer(config=config(), session=object())  # type: ignore[arg-type]


def test_each_turn_is_spoken_by_its_own_host_voice_from_the_approved_line() -> None:
    session = FakeGemini(
        [
            made(200, audio_body(data=b"AAAA", tokens=1000)),
            made(200, audio_body(data=b"BBBB", tokens=2000)),
        ]
    )
    result = tts_render.render_episode(
        SCRIPT, GeminiTtsSynthesizer(config=config(), session=session), voices=VOICES
    )
    assert result.audio == b"AAAABBBB"
    assert [segment.voice_id for segment in result.log.segments] == ["Kore", "Puck"]
    assert [call["json"]["contents"][0]["parts"][0]["text"] for call in session.calls] == [
        "zee-tee-see-ef target is quoted here.",
        "The other host answers.",
    ]
    assert result.log.total_cost_usd == pytest.approx(3000 / 1_000_000 * 3.5)
    tts_render.verify_render_log(SCRIPT, result.log, voices=VOICES)


def test_a_transient_retry_is_paid_for_once_and_counted_twice() -> None:
    """Three provider calls for two turns: the audio is taken twice, the attempts count three."""
    session = FakeGemini(
        [
            made(429, "busy"),
            made(200, audio_body(data=b"AAAA", tokens=1000)),
            made(200, audio_body(data=b"BBBB", tokens=2000)),
        ]
    )
    result = tts_render.render_episode(
        SCRIPT, GeminiTtsSynthesizer(config=config(), session=session), voices=VOICES
    )
    assert result.log.attempts == 3 and result.log.retries == 1
    assert result.log.total_cost_usd == pytest.approx(3000 / 1_000_000 * 3.5)


def test_provider_from_environment_is_absent_only_when_nothing_is_set() -> None:
    assert provider_from_environment({}) is None


def test_provider_from_environment_refuses_a_half_configured_environment() -> None:
    with pytest.raises(GeminiTtsError, match="GEMINI_TTS_MODEL"):
        provider_from_environment(
            {name: value for name, value in ENV.items() if name != "GEMINI_TTS_MODEL"}
        )


def test_provider_from_environment_builds_a_usable_synthesizer() -> None:
    session = FakeGemini([made(200, audio_body())])
    provider = provider_from_environment(ENV, session=session)
    assert isinstance(provider, GeminiTtsSynthesizer) and speak(provider).audio == MP3
